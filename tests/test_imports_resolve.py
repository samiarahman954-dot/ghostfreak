"""Static check: every `from ghosttraffic.X import Y` in the code base
points at a name that actually exists. Catches the class of "function
renamed/moved but one caller still points at the old name" bug chef hit
with sweep_all (v0.12.7). Runs in < 1 s.
"""
from __future__ import annotations

import ast
import importlib
import pathlib

import pytest


def _walk(root: pathlib.Path):
    for p in root.rglob("*.py"):
        try:
            # Explicit UTF-8: on Windows read_text() defaults to cp1252,
            # which breaks on any non-ASCII byte in our source (e.g. em
            # dashes in docstrings).
            yield p, ast.parse(p.read_text(encoding="utf-8"))
        except SyntaxError:
            continue


def test_every_internal_from_import_resolves():
    broken: list[str] = []
    for p, tree in _walk(pathlib.Path("src/ghosttraffic")):
        for node in ast.walk(tree):
            if not isinstance(node, ast.ImportFrom):
                continue
            if not node.module or not node.module.startswith("ghosttraffic"):
                continue
            # TYPE_CHECKING-only imports are evaluated by static checkers,
            # not at runtime — but we still want them correct so IDEs and
            # future lazy-import patterns don't break.
            try:
                m = importlib.import_module(node.module)
            except Exception as e:
                broken.append(f"{p}: module {node.module} → {e}")
                continue
            for n in node.names:
                if n.name == "*":
                    continue
                if not hasattr(m, n.name):
                    broken.append(
                        f"{p}: from {node.module} import {n.name} "
                        f"→ not defined")
    assert not broken, "broken internal imports:\n" + "\n".join(broken)
