"""Compare two local EVMs for a fixed journal update and rejected transition."""
import json
from pathlib import Path
import re

from amm_worker import measured
from phase26_engines import summarize


ADDRESS = "0x000000000000000000000000000000000000cafe"
CASES = {"accepted": "testObserveAccepted()", "rejected": "testObserveRejected()"}
WORD = re.compile(r"[0-9a-f]{64}")


def geth_observation(output):
    document, consumed = json.JSONDecoder().raw_decode(output.lstrip())
    tail = output.lstrip()[consumed:].strip().splitlines()
    storage = next(value["storage"] for key, value in document["accounts"].items()
                   if key.lower().removeprefix("0x") == ADDRESS[2:])
    slots = {int(key, 16): int(value, 16) for key, value in storage.items()}
    if set(slots) != {0, 1}:
        raise ValueError("unexpected_state_slots")
    if len(tail) == 1 and tail[0].startswith("0x") and WORD.fullmatch(tail[0][2:]):
        accepted, data = True, tail[0]
    elif tail in (["error: execution reverted"], ["0x", " error: execution reverted"]):
        accepted, data = False, "0x"
    else:
        raise ValueError("unrecognized_evm_call_outcome")
    return {"accepted": accepted, "data": data, "journal": slots[0], "neighbor": slots[1]}


def forge_observations(output):
    (suite,) = json.loads(output).values()
    rows = suite["test_results"]
    if set(rows) != set(CASES.values()):
        raise ValueError("unrecognized_foundry_observer")
    output = {}
    for case, name in CASES.items():
        record = rows[name]
        if record["status"] != "Success":
            raise ValueError("foundry_observer_failed")
        (log,) = record["logs"]
        data = log["data"].removeprefix("0x")
        words = [data[i:i + 64] for i in range(0, len(data), 64)]
        if len(log["topics"]) != 1 or len(words) not in (5, 6) or not all(WORD.fullmatch(word) for word in words):
            raise ValueError("unrecognized_foundry_event")
        accepted, offset, journal, neighbor, size = map(lambda value: int(value, 16), words[:5])
        if accepted not in (0, 1) or offset != 128 or size != (len(words) - 5) * 32:
            raise ValueError("invalid_foundry_event")
        output[case] = {"accepted": bool(accepted), "data": "0x" + "".join(words[5:]),
                        "journal": journal, "neighbor": neighbor}
    return output


def execute(invoke):
    binaries = ("/bin/geth-evm", "/bin/forge", "/bin/solc")
    if not all(Path(path).is_file() for path in binaries):
        return {"tool": "geth-evm", "status": "unavailable", "code": "optional_runtime_missing"}, None
    root = Path("/fixture/test/StateObserver.t.sol")
    bytecode = [Path(f"/models/state-{case}.hex").read_text().strip() for case in CASES]
    if re.findall(r'hex"([a-f0-9]+)"', root.read_text()) != bytecode:
        return {"tool": "geth-evm", "status": "blocked", "code": "runtime_code_digest_disagreement"}, None
    forge = measured(invoke, "forge-state", ("/bin/forge", "test", "--root", "/fixture", "--offline",
                                              "--use", "/bin/solc", "--out", "/scratch/state-out",
                                              "--cache-path", "/scratch/state-cache", "--threads", "1", "--evm-version", "london",
                                              "--match-contract", "StateObserver", "--json", "-vv"), 6)
    rows, checks = [forge], []
    try:
        if forge.get("exit_code") != 0:
            raise ValueError
        expected = forge_observations(forge["stdout"])
        for case in CASES:
            row = measured(invoke, "geth-" + case, ("/bin/geth-evm", "run", "--dump", "--receiver", ADDRESS,
                                                  "--prestate", "/models/state-genesis.json",
                                                  "--codefile", f"/models/state-{case}.hex"), 3)
            rows.append(row)
            if row.get("exit_code") != 0:
                raise ValueError
            actual = geth_observation(row["stdout"])
            checks.append({"case": case, "geth": actual, "forge": expected[case],
                           "matched": actual == expected[case]})
    except (ValueError, KeyError, TypeError, StopIteration, IndexError):
        pass
    accepted = len(checks) == len(CASES) and all(check["matched"] for check in checks)
    result = summarize("geth-evm", "Go Ethereum 1.17.11 / Forge comparison", rows, checks if accepted else [],
                       "evm_state_conformance_verified" if accepted else "evm_state_conformance_incomplete")
    comparison = dict(forge, status="completed" if any(item.get("forge") for item in checks) else "failed",
                      code="state_observer_measured" if len(checks) == len(CASES) else "state_observer_incomplete")
    return result, comparison
