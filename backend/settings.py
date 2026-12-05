"""Allowlisted server-only settings, with process environment taking precedence."""
import os
from pathlib import Path

LOCAL_FILE = Path(__file__).with_name(".env.local")


def read_settings(names, path=None):
    settings = {name: os.environ.get(name, "").strip() for name in names}
    if all(settings.values()):
        return settings
    try:
        lines = (path or LOCAL_FILE).read_text(encoding="utf-8-sig").splitlines()
    except FileNotFoundError:
        return settings
    for line in lines:
        name, sep, value = line.partition("=")
        name, value = name.strip(), value.strip()
        if sep and name in settings and not settings[name]:
            if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
                value = value[1:-1]
            settings[name] = value.strip()
    return settings

