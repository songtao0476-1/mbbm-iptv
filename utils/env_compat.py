"""Environment-variable compatibility layer.

MBBM-IPTV uses the MBBM_IPTV_* prefix. The legacy IPTV_API_* prefix is still
accepted so existing deployments keep working without an immediate rebuild.
"""

from __future__ import annotations

import os
from typing import Any

NEW_PREFIX = "MBBM_IPTV_"
LEGACY_PREFIX = "IPTV_API_"


def _names(name: str) -> tuple[str, str]:
    suffix = name[len(NEW_PREFIX):] if name.startswith(NEW_PREFIX) else name
    return NEW_PREFIX + suffix, LEGACY_PREFIX + suffix


def getenv(name: str, default: Any = None) -> Any:
    """Read a variable by its new name, falling back to the legacy name."""
    new_name, legacy_name = _names(name)
    value = os.environ.get(new_name)
    if value is None:
        value = os.environ.get(legacy_name)
    return default if value is None else value


def pop(name: str, default: Any = "") -> Any:
    """Remove and return a variable, checking new name first."""
    new_name, legacy_name = _names(name)
    if new_name in os.environ:
        return os.environ.pop(new_name)
    if legacy_name in os.environ:
        return os.environ.pop(legacy_name)
    return default


def both(name: str, value: str) -> dict[str, str]:
    """Return an env dict fragment that sets both new and legacy names."""
    new_name, legacy_name = _names(name)
    return {new_name: value, legacy_name: value}


def insert_both(environment: Any, name: str, value: str) -> None:
    """Insert both names into a QProcessEnvironment-like object."""
    new_name, legacy_name = _names(name)
    environment.insert(new_name, value)
    environment.insert(legacy_name, value)
