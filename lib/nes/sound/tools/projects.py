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
