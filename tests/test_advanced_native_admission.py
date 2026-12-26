"""Admission controls protect the compiler closure before educational source execution."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
import native_package as native


class NativeAdmissionTests(unittest.TestCase):
    def staged(self,language='rust'):
        original=ROOT/('assessments/advanced-native-'+language)
        temporary=tempfile.TemporaryDirectory();self.addCleanup(temporary.cleanup)
        base=Path(temporary.name)/'package';base.mkdir()
        for path in original.rglob('*'):
            relative=path.relative_to(original);destination=base/relative
            if path.is_dir():destination.mkdir(exist_ok=True)
            else:destination.write_bytes(path.read_bytes())
        return base,sha256((base/native.MANIFEST).read_bytes()).hexdigest()

    def test_manifest_closure_is_not_directory_inventory_only(self):
        base,pin=self.staged();native.read_package(base,pin)
        (base/'src/ledger.rs').write_text('pub fn unrelated() {}')
        with self.assertRaisesRegex(native.Denied,'source_digest_mismatch'):native.read_package(base,pin)

    def test_undeclared_source_and_build_scripts_are_rejected(self):
        base,pin=self.staged();(base/'build.rs').write_text('fn main() {}')
        with self.assertRaises(native.Denied):native.read_package(base,pin)
        with self.assertRaisesRegex(native.Denied,'rust_attribute_denied'):native.rust_policy(b'#[path="elsewhere.rs"] mod other;')
        with self.assertRaisesRegex(native.Denied,'rust_macro_denied'):native.rust_policy(b'fn main(){include!("extra.rs");}')

    def test_go_dependency_and_codegen_directives_do_not_enter_closure(self):
        base,pin=self.staged('go');manifest=json.loads((base/native.MANIFEST).read_bytes())
        blobs={name:(base/name).read_bytes() for name in manifest['files']}
        blobs['go.mod']+=b'require example.com/remote v1.0.0\n'
        with self.assertRaisesRegex(native.Denied,'go_module_policy'):native.inspect(manifest,blobs)
        blobs['go.mod']=(base/'go.mod').read_bytes();blobs['main.go']=b'//go:generate touch generated\npackage main\n'
        with self.assertRaisesRegex(native.Denied,'go_directive_denied'):native.inspect(manifest,blobs)

    def test_boolean_exit_and_arbitrary_compiler_arguments_are_rejected(self):
        cases={'schema':1,'cases':[{'id':'a','stdin':'','stdout':'','stderr':'','exit':True}]}
        with self.assertRaisesRegex(native.Denied,'case_exit'):native.cases(json.dumps(cases).encode())
        base,_=self.staged();manifest=json.loads((base/native.MANIFEST).read_bytes());manifest['compiler_args']=['--extern=other']
        with self.assertRaisesRegex(native.Denied,'compiler_arguments_denied'):native.shape(manifest)

    def test_casefold_collisions_and_path_traversal_are_rejected(self):
        for path in ('../escape','src/../escape','D:/escape','src\\escape','src/NUL.rs'):
            with self.subTest(path=path),self.assertRaises(native.Denied):native.rel(path)
        base,_=self.staged();manifest=json.loads((base/native.MANIFEST).read_bytes());manifest['files']['SRC/main.rs']='0'*64
        with self.assertRaisesRegex(native.Denied,'case_collision'):native.shape(manifest)


if __name__=='__main__':unittest.main()
