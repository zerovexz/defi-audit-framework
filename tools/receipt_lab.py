"""Two roles for a project-owned local settlement test. No network or chain I/O."""
import hashlib
import hmac
import json
import sys


FIXTURE_KEY = b"project-owned-phase14-public-test-key"
DOMAIN = "local-phase14-lane"
ASSET = "fixture-unit"
FIELDS = ("domain", "asset", "sequence", "units")


def commitment(fields):
    encoded = json.dumps(fields, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")
    return hmac.new(FIXTURE_KEY, encoded, hashlib.sha256).hexdigest()


def source():
    packets = []
    for sequence, units in ((1, 7), (2, 5)):
        fields = {"domain": DOMAIN, "asset": ASSET, "sequence": sequence, "units": units}
        packets.append(dict(fields, commitment=commitment(fields)))
    separate = {"domain": "other-local-lane", "asset": ASSET, "sequence": 1, "units": 7}
    return {"escrow": 12, "packets": packets, "other_lane": dict(separate, commitment=commitment(separate))}


def destination(deliveries, *, next_receipt=1, supply=0):
    if not isinstance(deliveries, list) or not 1 <= len(deliveries) <= 16:
        raise ValueError
    outcomes = []
    for attempt in deliveries:
        packet = attempt["packet"]
        fields = {key: packet[key] for key in FIELDS}
        signature = packet["commitment"]
        if (type(signature) is not str or len(signature) != 64 or not signature.isascii()
                or not hmac.compare_digest(signature, commitment(fields))):
            outcome = "bad_commitment"
        elif fields["domain"] != DOMAIN or fields["asset"] != ASSET:
            outcome = "wrong_route"
        elif type(fields["sequence"]) is not int or fields["sequence"] != next_receipt:
            outcome = "out_of_order"
        elif attempt["ready"] is not True:
            outcome = "unavailable"
        elif attempt["final"] is not True:
            outcome = "unfinalized"
        elif type(fields["units"]) is not int or not 1 <= fields["units"] <= 100:
            outcome = "unapproved_quantity"
        else:
            next_receipt += 1
            supply += fields["units"]
            outcome = "accepted"
        outcomes.append({"outcome": outcome, "supply": supply, "next_receipt": next_receipt})
    return outcomes


def snapshot_digest(payload):
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")
    return hashlib.sha256(encoded).hexdigest()


def checkpoint(deliveries):
    observed, = destination(deliveries)
    if observed["outcome"] != "accepted":
        raise ValueError
    packet = deliveries[0]["packet"]
    expected = source()["packets"][0]
    if packet != expected:
        raise ValueError
    payload = {"version": 1, "domain": DOMAIN, "asset": ASSET, "next_receipt": observed["next_receipt"],
               "supply": observed["supply"], "accepted_commitments": [expected["commitment"]]}
    return {"payload": payload, "sha256": snapshot_digest(payload)}


def resume(request):
    saved = request["checkpoint"]
    payload = saved["payload"]
    if (set(saved) != {"payload", "sha256"}
            or set(payload) != {"version", "domain", "asset", "next_receipt", "supply", "accepted_commitments"}
            or type(payload["version"]) is not int or payload["version"] != 1
            or payload["domain"] != DOMAIN or payload["asset"] != ASSET
            or type(payload["next_receipt"]) is not int or payload["next_receipt"] != 2
            or type(payload["supply"]) is not int
            or not hmac.compare_digest(saved["sha256"], snapshot_digest(payload))):
        raise ValueError
    expected = source()["packets"][0]
    if payload["accepted_commitments"] != [expected["commitment"]] or payload["supply"] != expected["units"]:
        raise ValueError
    return destination(request["deliveries"], next_receipt=payload["next_receipt"], supply=payload["supply"])


def main(argv):
    if argv == ["source"]:
        result = source()
    elif len(argv) == 1 and argv[0] in {"destination", "checkpoint", "resume"}:
        data = sys.stdin.buffer.read(16385)
        if len(data) > 16384:
            return 2
        value = json.loads(data)
        result = {"destination": destination, "checkpoint": checkpoint, "resume": resume}[argv[0]](value)
    else:
        return 2
    print(json.dumps(result, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (ValueError, KeyError, TypeError, RecursionError):
        sys.exit(2)
