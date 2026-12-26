"""Trusted, narrowly scoped credential lookup for named provider slots."""
import os

from providers import ProviderError, load_selected

OMNI_SLOT = "OMNI_API_KEY"
BOONGLE_SLOT = "BOONGLE_API_KEY"
ABL_SLOTS = ("ABL_API_KEY", "ABL_HEAD_KEY", "ABL_HEAVY_KEY", "ABL_MEDIUM_KEY",
             "ABL_LIGHT_KEY", "ABL_MAIN_KEY", "ABL_WORKER1_KEY", "ABL_WORKER2_KEY", "ABL_WORKER3_KEY")


def windows_user_value(name):
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as key:
            value, kind = winreg.QueryValueEx(key, name)
        if kind == winreg.REG_SZ and isinstance(value, str) and value.strip():
            return value.strip()
    except (ImportError, OSError):
        pass
    return None


def provider_secrets(path, names, project_loader=load_selected):
    from_project = [name for name in names if name not in ABL_SLOTS and name not in {BOONGLE_SLOT, OMNI_SLOT}]
    secrets = project_loader(path, from_project)
    for name in names:
        if name in ABL_SLOTS:
            value = windows_user_value(name)
            if value:
                secrets[name] = value
    if OMNI_SLOT in names:
        value = os.environ.get(OMNI_SLOT) or windows_user_value(OMNI_SLOT)
        if value:
            secrets[OMNI_SLOT] = value.strip()
    if BOONGLE_SLOT in names:
        value = windows_user_value(BOONGLE_SLOT)
        if value is None:
            raise ProviderError("missing_boongle_credential") from None
        if value:
            secrets[BOONGLE_SLOT] = value
    return secrets
