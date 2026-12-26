"""Provider configuration, readiness checks and an offline broker contract."""
import json
from pathlib import Path
import re
import sys
from threading import Lock
from urllib.parse import urlsplit


class ProviderError(ValueError):
    """Error messages are fixed codes and never reflect remote or secret input."""


def origin(endpoint):
    if not isinstance(endpoint, str) or re.search(r"[\s\\%]", endpoint):
        raise ProviderError("invalid_endpoint")
    try:
        url = urlsplit(endpoint)
        if (url.scheme != "https" or not url.hostname or url.username is not None
                or url.password is not None or url.query or url.fragment
                or not re.fullmatch(r"[a-z0-9.-]+", url.hostname)):
            raise ProviderError("invalid_endpoint")
        return "https://" + url.hostname + (f":{url.port}" if url.port not in (443, None) else "")
    except ValueError:
        raise ProviderError("invalid_endpoint") from None


def validate(config):
    if not isinstance(config, dict) or set(config) != {"schema", "providers"}:
        raise ProviderError("invalid_profiles")
    profiles = config["providers"]
    if config["schema"] != 1 or not isinstance(profiles, list) or len(profiles) > 32:
        raise ProviderError("invalid_profiles")
    slots = set()
    identifiers = set()
    for profile in profiles:
        if not isinstance(profile, dict) or set(profile) != {
            "id", "role", "enabled", "endpoint", "model", "credential_origin",
            "credential_names", "budget_micros", "max_requests", "concurrency",
        }:
            raise ProviderError("invalid_profile")
        identifier = profile["id"]
        if (not isinstance(identifier, str) or not re.fullmatch(r"[a-z][a-z0-9_-]{0,31}", identifier)
                or identifier in identifiers or type(profile["enabled"]) is not bool
                or profile["role"] not in ("primary", "worker") or
                not isinstance(profile["model"], str) or len(profile["model"]) > 128):
            raise ProviderError("invalid_profile")
        identifiers.add(identifier)
        if origin(profile["endpoint"]) != profile["credential_origin"]:
            raise ProviderError("credential_origin_mismatch")
        names = profile["credential_names"]
        if not isinstance(names, list) or not 1 <= len(names) <= 16:
            raise ProviderError("invalid_credential_slots")
        for name in names:
            if not isinstance(name, str) or not re.fullmatch(r"[A-Z][A-Z0-9_]{0,63}", name) or name in slots:
                raise ProviderError("invalid_credential_slots")
            slots.add(name)
        for field in ("budget_micros", "max_requests", "concurrency"):
            if type(profile[field]) is not int or profile[field] < 0:
                raise ProviderError("invalid_limit")
        if profile["concurrency"] > 16:
            raise ProviderError("invalid_limit")
    for role in ("primary", "worker"):
        if sum(p["enabled"] and p["role"] == role for p in profiles) > 1:
            raise ProviderError("ambiguous_provider_role")
    return profiles


def readiness(profiles, secrets):
    result = []
    for profile in profiles:
        available = sum(bool(secrets.get(name)) for name in profile["credential_names"])
        if not profile["enabled"]:
            status = "disabled"
        elif not profile["model"]:
            status = "missing_model"
        elif available == 0:
            status = "missing_credential"
        elif not all(profile[k] for k in ("budget_micros", "max_requests", "concurrency")):
            status = "limit_zero"
        else:
            status = "configured_unverified"
        result.append({"id": profile["id"], "role": profile["role"], "status": status,
                       "credential_slots_present": available, "credential_slots": len(profile["credential_names"])})
    ready = {p["role"] for p in result if p["status"] == "configured_unverified"}
    return {"modes": {"deterministic": "ready", "ai_assisted": "mock_configured" if "primary" in ready else "unavailable",
                      "worker": "mock_configured" if ready == {"primary", "worker"} else "unavailable"},
            "transport": "offline_only", "profiles": result}


def load_selected(path, names):
    """Trusted broker only. Calls must explicitly select and authorize slots."""
    allowed = set(names)
    if not allowed:
        return {}
    secrets = {}
    try:
        with path.open("rb") as stream:
            raw = stream.read(65537)
        if len(raw) > 65536:
            raise ProviderError("credential_file_too_large")
        for line in raw.decode("utf-8-sig").splitlines():
            name, sep, value = line.partition("=")
            name = name.strip()
            if sep and name in allowed:
                if name in secrets:
                    raise ProviderError("duplicate_credential_slot")
                value = value.strip()
                if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
                    value = value[1:-1]
                secrets[name] = value
        return secrets
    except ProviderError:
        raise
    except (OSError, UnicodeError):
        raise ProviderError("credential_file_unavailable") from None


class OfflineTransport:
    """Fixed synthetic responses. This object has no networking methods."""
    def request(self, endpoint, model, credential, case):
        if case == "unauthorized":
            return 401, {}
        if case == "quota":
            return 429, {}
        if case == "echo":
            return 200, {"disposition": credential}
        return 200, {"disposition": "reviewed"}


class Broker:
    def __init__(self, profile, secrets):
        self.profile = validate({"schema": 1, "providers": [profile]})[0].copy()
        self.profile["credential_names"] = tuple(profile["credential_names"])
        self._secrets = {name: secrets.get(name) for name in profile["credential_names"]}
        self.transport = OfflineTransport()
        self.lock = Lock()
        self.active = self.requests = self.reserved = 0
        self.stopped = False

    def review_fixture(self, slot, case="ok"):
        profile = self.profile
        if case not in ("ok", "unauthorized", "quota", "echo"):
            raise ProviderError("unknown_fixture")
        with self.lock:
            if not profile["enabled"] or not profile["model"]:
                raise ProviderError("provider_disabled")
            if self.stopped:
                raise ProviderError("provider_stopped")
            credential = self._secrets.get(slot)
            if not credential:
                raise ProviderError("missing_credential")
            # Each mock request reserves one synthetic micro-unit. Live rates need a separate quote.
            if self.requests >= profile["max_requests"] or self.reserved >= profile["budget_micros"]:
                raise ProviderError("budget_exhausted")
            if self.active >= profile["concurrency"]:
                raise ProviderError("concurrency_limited")
            self.active += 1
            self.requests += 1
            self.reserved += 1
        try:
            status, body = self.transport.request(profile["endpoint"], profile["model"], credential, case)
            if status in (401, 403, 429):
                with self.lock:
                    self.stopped = True
                raise ProviderError("provider_auth_or_quota")
            if status != 200 or body != {"disposition": "reviewed"}:
                raise ProviderError("invalid_response")
            return {"status": "mock_success", "disposition": "reviewed"}
        finally:
            with self.lock:
                self.active -= 1


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    try:
        if sys.argv[1:] != ["status"]:
            raise ProviderError("invalid_arguments")
        with (root / "config/providers.json").open("rb") as stream:
            config = json.loads(stream.read(65536))
        print(json.dumps(readiness(validate(config), {})))
    except (OSError, ValueError):
        print('{"status":"blocked","code":"profile_or_command_invalid"}')
        sys.exit(2)
