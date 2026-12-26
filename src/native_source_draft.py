"""Draft and regrade stdlib Go source cases through the existing offline native jail."""
from base64 import b64decode
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from uuid import uuid4

from foundation import Blocked,bounded_read,local_path
import ingestion
import integrated_assessment as app
import native_package
import package_preparation as prep
import verification

PATH=re.compile(r"specifications/intake/[a-z][a-z0-9-]{0,39}\.native\.json")
RUNNER="tools/native_package_runner.sh"
INPUTS=(RUNNER,"src/native_package.py","tools/native_package_entry.py","tools/advanced_go_headers.py",
        "research/advanced-program/native/go-headers.json")


def draft(root,path,pin,write_pin=None):
    spec=prep.pinned(root,path,pin,PATH)
    verification.fields(spec,("schema","name","source","entry","files","cases","policy"))
    if (type(spec["schema"]) is not int or spec["schema"]!=1
            or not verification.matches(verification.NAME,spec["name"])
            or spec["source"]!=f"assessments/{spec['name']}"
            or type(spec["files"]) is not list or not 2<=len(spec["files"])<=16
            or any(not isinstance(name,str) or not re.fullmatch(r"(?:[a-z][a-z0-9_-]*/)*(?:go\.mod|[a-z][a-z0-9_-]*\.go)",name)
                   for name in spec["files"])
            or len(set(spec["files"]))!=len(spec["files"])):
        raise Blocked("fresh_native_scope")
    verification.fields(spec["policy"],("path","sha256"))
    policy=spec["policy"]
    if (not verification.matches(re.compile(r"specifications/financial/[a-z0-9-]+\.md"),policy["path"])
            or app.pin(root,policy["path"])!=policy):
        raise Blocked("fresh_native_policy_changed")
    source=ingestion.repository_path(root,spec["source"])
    blobs={name:bounded_read(local_path(source,name),262144) for name in spec["files"]}
    cases={"schema":1,"cases":spec["cases"]}
    blobs["cases.json"]=prep.encoded(cases)
    manifest={"schema":1,"language":"go","toolchain":"1.27.5","entry":spec["entry"],
              "compiler_args":[],"files":{name:sha256(data).hexdigest() for name,data in blobs.items()}}
    native_package.shape(manifest)
    inspection=native_package.inspect(manifest,blobs)
    preview={"schema":1,"authoring_input":{"path":path,"sha256":pin},"source":spec["source"],
             "manifest":manifest,"manifest_sha256":sha256(prep.encoded(manifest)).hexdigest(),
             "runner_inputs":[app.pin(root,file) for file in INPUTS],"modules":inspection["modules"],
             "case_count":len(inspection["cases"]),"execution_performed":False,"network":False}
    digest=verification.assessment_digest(preview)
    preview["preview_sha256"]=digest
    if write_pin is not None:
        if write_pin!=digest:
            raise Blocked("fresh_native_exact_preview_required")
        prep.put(root,f"{spec['source']}/cases.json",cases)
        prep.put(root,f"{spec['source']}/native-package.json",manifest)
        native_package.read_package(source,preview["manifest_sha256"])
    return preview


def grade(root,preview,evidence):
    manifest,_,inputs,_=native_package.read_package(root/preview["source"],preview["manifest_sha256"])
    isolation=evidence["observer_isolation"]
    version=evidence["version"]
    compiler=evidence["compile"]
    expected_version=f"go version go{manifest['toolchain']} linux/amd64"
    if (isolation["compiler_uid"]!=65534 or isolation["runtime_uid"]!=65533
            or isolation["fresh_case_working_directory"] is not True
            or any(item["exit_code"]!=0 or item["output_complete"] is not True for item in (version,compiler))
            or b64decode(version["stdout_b64"],validate=True).decode().strip()!=expected_version):
        raise Blocked("fresh_native_compiler_identity")
    if (evidence["manifest_sha256"]!=preview["manifest_sha256"]
            or evidence["file_sha256"]!=manifest["files"] or evidence["language"]!="go"
            or evidence["provider_calls"]!=0
            or evidence["observer_isolation"]["binary"]!="sealed_memfd"
            or set(evidence["source_closure"])!={name for name in manifest["files"] if name.endswith(".go")}
            or not verification.matches(verification.DIGEST,evidence["binary_sha256"])
            or [row["id"] for row in evidence["cases"]]!=[case["id"] for case in inputs["cases"]]):
        raise Blocked("fresh_native_evidence_identity")
    output={}
    for observed,expected in zip(evidence["cases"],inputs["cases"]):
        if (b64decode(observed["stdin_b64"],validate=True)!=expected["stdin"].encode()
                or observed["binary_sha256"]!=evidence["binary_sha256"]):
            raise Blocked("fresh_native_case_input_changed")
        if observed["status"]!="exited" or observed["output_complete"] is not True:
            status="incomplete"
        elif (observed["exit_code"]==expected["exit"]
                and b64decode(observed["stdout_b64"],validate=True)==expected["stdout"].encode()
                and b64decode(observed["stderr_b64"],validate=True)==expected["stderr"].encode()):
            status="verified"
        else:
            status="discrepancy"
        output[expected["id"]]=status
    return output


def execute(root,path,pin,approval):
    preview=draft(root,path,pin)
    if preview["preview_sha256"]!=approval:
        raise Blocked("fresh_native_exact_preview_required")
    native_package.read_package(root/preview["source"],preview["manifest_sha256"])
    run=f"runs/fresh-native-source/{uuid4().hex}"
    app.immutable(root,run+"/approval.json",preview)
    linux="/mnt/"+root.as_posix()[0].lower()+root.as_posix()[2:]
    argv=["wsl.exe","-d","Ubuntu-24.04","-u","root","--","/bin/bash",f"{linux}/{RUNNER}",
          preview["source"],preview["manifest_sha256"]]
    try:
        process=subprocess.run(argv,capture_output=True,timeout=210)
        stdout,stderr,code=process.stdout,process.stderr,process.returncode
    except subprocess.TimeoutExpired as error:
        stdout,stderr,code=error.stdout or b"",error.stderr or b"",None
    folder=local_path(root,run)
    (folder/"stdout.json").write_bytes(stdout)
    (folder/"stderr.log").write_bytes(stderr)
    result={"schema":1,"approval":app.pin(root,run+"/approval.json"),"stdout":app.pin(root,run+"/stdout.json"),
            "stderr":app.pin(root,run+"/stderr.log"),"exit_code":code,"cases":{},"status":"incomplete"}
    try:
        evidence=json.loads(stdout)
        result["cases"]=grade(root,preview,evidence)
        result["source_closure"]=evidence["source_closure"]
        result["binary_sha256"]=evidence["binary_sha256"]
        result["status"]=("verified" if code==0 and set(result["cases"].values())=={"verified"}
                          else "discrepancy" if "discrepancy" in result["cases"].values() else "incomplete")
    except (ValueError,TypeError,KeyError):
        pass
    return app.immutable(root,run+"/grade.json",result),result
