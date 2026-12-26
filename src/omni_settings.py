"""Load the project-owned Omni profile from protected environment settings."""
import os
import re

from provider_credentials import OMNI_SLOT, windows_user_value
from providers import ProviderError


ENDPOINT = "https://sub.omniai.cc/v1/responses"
ISSUER = "https://sub.omniai.cc"
MODEL = "gpt-6.3-astra"
PRICING = ("OMNI_INPUT_MICROUSD_PER_MILLION", "OMNI_OUTPUT_MICROUSD_PER_MILLION", "OMNI_MAX_MICROUSD")
ACCOUNT = "omni-astra"


def setting(name):
    value = os.environ.get(name) or windows_user_value(name)
    return value.strip() if value else None


def uses_omni(profile):
    return OMNI_SLOT in profile.get("credential_names", ())


def check(profile):
    if not uses_omni(profile) and profile.get("credential_origin") != ISSUER:
        return
    if (profile.get("credential_names") != [OMNI_SLOT] or profile.get("endpoint") != ENDPOINT
            or profile.get("credential_origin") != ISSUER or profile.get("model") != MODEL
            or profile.get("api") != "responses" or profile.get("role") != "primary"
            or profile.get("account") != ACCOUNT or profile.get("concurrency") != 1):
        raise ProviderError("omni_profile_mismatch")


def amount(name, default=None, maximum=10**12):
    value = setting(name)
    if value is None and default is not None:
        return default
    if value is None or not re.fullmatch(r"[0-9]{1,13}", value) or not 1 <= int(value) <= maximum:
        raise ProviderError("omni_spending_policy_unconfigured")
    return int(value)


def configuration(*, stream=True, unpriced_probe=False, unpriced_review=False):
    unpriced = unpriced_probe or unpriced_review
    rates = (0, 0, 0) if unpriced else tuple(amount(name) for name in PRICING)
    requests = 1 if unpriced_probe else amount("OMNI_MAX_REQUESTS", 1000000 if unpriced_review else 1, 1000000)
    return {"schema": 1, "providers": [{
        "id": "omni-primary", "role": "primary", "enabled": True, "api": "responses",
        "endpoint": ENDPOINT, "credential_origin": ISSUER, "model": MODEL,
        "credential_names": [OMNI_SLOT], "account": ACCOUNT, "concurrency": 1,
        "max_requests": requests, "requests_per_minute": 1, "budget_micros": rates[2],
        "input_micros_per_million": rates[0], "output_micros_per_million": rates[1],
        "input_limit": amount("OMNI_LOCAL_INPUT_LIMIT", 8192, 65536),
        "output_limit": amount("OMNI_LOCAL_OUTPUT_LIMIT", 512, 4096), "stream": stream,
        **({"service_tier": tier} if not unpriced_probe and (tier := setting("OMNI_SERVICE_TIER")) else {}),
    }]}
