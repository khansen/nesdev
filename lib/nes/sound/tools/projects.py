#!/usr/bin/env python3
"""Single source of truth for tracked NES music projects and their capabilities."""

from __future__ import annotations

import json
import os
from typing import Dict, List, Set

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REGISTRY_PATH = os.path.join(SCRIPT_DIR, "projects.json")


def load_registry(path: str = REGISTRY_PATH) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if data.get("format") != "nesdev-music-projects-v1":
        raise RuntimeError(f"Unsupported project registry format in {path}: {data.get('format')!r}")
    return data


_REG = load_registry()

ORIGINAL_NINE: List[str] = list(_REG["original_nine"])
PROJECT_SPECS: Dict[str, dict] = dict(_REG["projects"])
ALL_PROJECTS: List[str] = list(PROJECT_SPECS.keys())
ROM_PROJECTS: List[str] = [p for p, s in PROJECT_SPECS.items() if s.get("rom")]
NSF_ONLY_PROJECTS: List[str] = [p for p, s in PROJECT_SPECS.items() if not s.get("rom")]
TWO_SONG_PROJECTS: Set[str] = {p for p, s in PROJECT_SPECS.items() if s.get("two_song")}
DMC_PROJECTS: Set[str] = {p for p, s in PROJECT_SPECS.items() if s.get("has_dmc_starts")}
DMC_MUTE_BUTTON_PROJECTS: Set[str] = {
    p for p, s in PROJECT_SPECS.items()
    if (s.get("controls") or {}).get("dmc")
}


def get_project(slug: str) -> dict:
    if slug not in PROJECT_SPECS:
        raise KeyError(f"Unknown project {slug!r}")
    return PROJECT_SPECS[slug]


def is_nsf_only(slug: str) -> bool:
    return not bool(get_project(slug).get("rom"))


def has_rom(slug: str) -> bool:
    return bool(get_project(slug).get("rom"))


def nsf_artist(spec: dict) -> str:
    """Prefer original artists. Longer collaborations have an explicit short form."""
    def printable(value):
        return isinstance(value, str) and value.strip() and value.isascii() and value.isprintable()

    names = spec["credits"]
    if not isinstance(names, list) or not names or not all(map(printable, names)):
        raise ValueError(f"{spec['title']}: expected printable ASCII artist credits")
    original = spec.get("artist", ", ".join(names))
    if not printable(original) or len(original) > 31:
        raise ValueError(f"{spec['title']}: supply an NSF artist credit of 1-31 bytes")
    for suffix in (" / arr. Kent Hansen", " / arr. K.Hansen"):
        if len(original + suffix) <= 31:
            return original + suffix
    return original


def default_nsf_artist(directory: str) -> str:
    """Use the original default for unregistered projects in progress."""
    spec = PROJECT_SPECS.get(os.path.basename(directory))
    return nsf_artist(spec) if spec is not None else "Kent Hansen"


if __name__ == "__main__":
    # Read-only query for nsf.mk when checking a previously linked NSF.
    print(default_nsf_artist(os.getcwd()))
