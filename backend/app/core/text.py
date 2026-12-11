"""Small text helpers shared by repositories and services (no framework imports)."""

from __future__ import annotations

import re


def normalize_skill_name(name: str) -> str:
    """'  Spring  Boot ' -> 'spring boot'. Keeps symbols that matter (c++, c#, .net, node.js)."""
    return re.sub(r"\s+", " ", name.strip()).lower()
