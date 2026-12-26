"""Acquire only missing required direct archives from the pinned Token-2022 release lock."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import sys
import tarfile
import tomllib
from urllib.error import URLError
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler, Request

sys.path.insert(0,str(Path(__file__).resolve().parent))
import token2022_locked_cone as cone
from foundation import Blocked,bounded_read,local_path
from product_acceptance import put

ROOT=cone.preflight.ROOT
LIMIT=16 << 20
CACHE="tools/downloads/local-svm/resolver"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise Blocked("unexpected_registry_redirect")


def acquire(row):
    name,version=row["package"],row["version"]
    if not re.fullmatch(r"[a-z0-9_-]+",name) or not re.fullmatch(r"\d+\.\d+\.\d+[a-zA-Z0-9.+-]*",version):
        raise Blocked("unapproved_registry_package_name")
    archive=f"{name}-{version}.crate"
    url=f"https://static.crates.io/crates/{name}/{archive}"
    if url!=row["distribution"]:
        raise Blocked("unapproved_registry_origin")
    target=local_path(ROOT,f"{CACHE}/{archive}")
    if target.exists():
        data=bounded_read(target,LIMIT)
    else:
        # Public CDN only. No proxy credentials, authorization headers or ambient tool configuration.
        client=build_opener(ProxyHandler({}),NoRedirect())
        request=Request(url,headers={"User-Agent":"Local-Token2022-Pin-Verification/1"})
        try:
            with client.open(request,timeout=12) as result:
                data=result.read(LIMIT+1)
        except (URLError,TimeoutError) as error:
            status=getattr(error,"code",None)
            return {**row,"status":"unavailable","http_status":status,"error_kind":type(error).__name__}
    if len(data)>LIMIT or sha256(data).hexdigest()!=row["sha256"]:
        raise Blocked("token2022_acquired_crate_hash_mismatch")
    with tarfile.open(fileobj=BytesIO(data),mode="r:gz") as tar:
        manifest=tar.getmember(f"{name}-{version}/Cargo.toml")
        if not manifest.isfile() or manifest.size>256*1024:
            raise Blocked("token2022_acquired_crate_manifest_layout")
        with tar.extractfile(manifest) as stream:
            package=tomllib.loads(stream.read().decode())["package"]
    if (package["name"],package["version"])!=(name,version):
        raise Blocked("token2022_acquired_crate_identity_changed")
    put(target,data)
    return {**row,"status":"retained_checksum_verified","path":target.relative_to(ROOT).as_posix(),
            "license":package.get("license"),"license_file":package.get("license-file"),
            "declared_build":package.get("build"),"executed":False}


def run():
    report=cone.report()
    with ThreadPoolExecutor(max_workers=4) as worker:
        records=list(worker.map(acquire,report["next_required_inputs"]))
    summary={"schema":1,"lock_sha256":report["lock_sha256"],"records":records,
             "verified":sum(row["status"]=="retained_checksum_verified" for row in records),
             "requested":len(records),"compiled":False}
    raw=(json.dumps(summary,indent=2,sort_keys=True)+"\n").encode()
    receipt=ROOT/f"research/reserve-settlement/token2022-ingress/{sha256(raw).hexdigest()}.json"
    put(receipt,raw)
    return {"receipt":receipt.relative_to(ROOT).as_posix(),"verified":summary["verified"],"requested":summary["requested"]}


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True))
