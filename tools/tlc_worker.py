"""Run TLC's bounded, project-owned settlement controls in the model jail."""
from pathlib import Path
import os
import re
import shutil

from amm_worker import measured


JAVA = Path("/jre/bin/java")
JAR = Path("/models/tla2tools.jar")
LOADER = "/lib64/ld-linux-x86-64.so.2"
FLAGS = ("-Xint", "-Xms16m", "-Xmx96m", "-Xss512k", "-XX:ActiveProcessorCount=1",
         "-XX:-UseContainerSupport", "-XX:+UseSerialGC", "-Djava.io.tmpdir=/scratch", "-Djava.home=/jre")
STATS = re.compile(r"(\d+) states generated, (\d+) distinct states found, (\d+) states left on queue\.")


def outcome(profile, result):
    output = result.get("stdout", "")
    matches = STATS.findall(output)
    if result["status"] != "completed" or not matches:
        return "incomplete", None
    counts = dict(zip(("generated", "distinct", "queued"), map(int, matches[-1])))
    if (profile == "Verified" and result["exit_code"] == 0 and not counts["queued"]
            and "Finished checking temporal properties" in output
            and "Model checking completed. No error has been found." in output):
        return "verified", counts
    if (profile == "Incorrect" and result["exit_code"] == 12
            and "Error: Invariant IncorrectNoDelivery is violated." in output):
        return "incorrect_invariant_rejected", counts
    return "incomplete", counts


def execute(invoke):
    if not JAVA.is_file() or not JAR.is_file():
        return {"tool": "tlc-settlement", "status": "unavailable", "code": "optional_runtime_missing"}
    shutil.copyfile("/models/AsyncSettlement.tla", "/scratch/AsyncSettlement.tla")
    runs = []
    for profile in ("Verified", "Incorrect"):
        # JVM temporary-file entropy comes from getrandom without exposing a host device in the jail.
        seed_file = Path("/scratch", "tlc-entropy-" + profile.lower())
        seed_file.write_bytes(os.urandom(4096))
        row = measured(invoke, "tlc-" + profile.lower(), (
            LOADER, "--library-path", "/jre/lib:/jre/lib/server", "--argv0", str(JAVA), str(JAVA),
            *FLAGS, "-Djava.security.egd=" + seed_file.as_uri(), "-cp", str(JAR), "tlc2.TLC", "-workers", "1",
            "-seed", "1", "-metadir", "/scratch/tlc-" + profile.lower(),
            "-config", "/models/" + profile + ".cfg", "AsyncSettlement.tla"), 5)
        seed_file.unlink()
        verdict, counts = outcome(profile, row)
        runs.append(dict(row, property="O13-SETTLEMENT-RECOVERY", control=profile.lower(),
                         verdict=verdict, state_counts=counts))
    control_ok = [row["verdict"] for row in runs] == ["verified", "incorrect_invariant_rejected"]
    status = "completed" if control_ok else "failed"
    if any(row["status"] == "timed_out" for row in runs):
        status = "timed_out"
    return {"tool": "tlc-settlement", "version": "TLC 1.8.0 / Temurin 17.0.17+10",
            "status": status, "code": "controls_verified" if control_ok else "tlc_controls_incomplete",
            "wall_ms": sum(row["wall_ms"] for row in runs),
            "child_cpu_ms": sum(row["child_cpu_ms"] for row in runs),
            "cumulative_child_peak_kib": max(row["cumulative_child_peak_kib"] for row in runs),
            "timeout_seconds": 5, "checks": runs}
