#!/usr/bin/env python3
"""Render each template as `mcpp new` does, point its dependency at this checkout, build and run it.

    test_template.py [<template> ...]      default: every directory under templates/

The rendering substitutes {{project.name}}, {{self.name}} (the qualified package selector) and
{{self.version}}; the rendered manifest must name this package by an unquoted key at this
version. The dependency is then replaced by `{ path = <this checkout> }` and the project is
built with --strict and run. The mcpp to run is $MCPP, or `mcpp` on PATH.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def render(source: Path, target: Path, values: dict[str, str]) -> None:
    for path in sorted(source.rglob("*")):
        if path.is_dir() or path.name == "template.toml":
            continue
        relative = path.relative_to(source)
        out = target / (relative.with_suffix("") if relative.suffix == ".in" else relative)
        out.parent.mkdir(parents=True, exist_ok=True)
        text = path.read_text(encoding="utf-8")
        for key, value in values.items():
            text = text.replace("{{" + key + "}}", value)
        out.write_text(text, encoding="utf-8")


def main() -> int:
    package = tomllib.loads((ROOT / "mcpp.toml").read_text(encoding="utf-8"))["package"]
    identity, version = f"{package['namespace']}.{package['name']}", package["version"]
    names = sys.argv[1:] or sorted(p.name for p in (ROOT / "templates").iterdir() if p.is_dir())
    mcpp = os.environ.get("MCPP", "mcpp")
    for name in names:
        # Under target/ of this checkout, not a temporary directory: the mcpp of .xlings.json is a
        # project-scoped shim that runs only inside this repository.
        project = ROOT / "target" / "templates" / name / "quickstart"
        shutil.rmtree(project, ignore_errors=True)
        render(ROOT / "templates" / name, project,
               {"project.name": "quickstart", "self.name": identity, "self.version": version})
        manifest = project / "mcpp.toml"
        lines = manifest.read_text(encoding="utf-8").splitlines()
        matches = [i for i, line in enumerate(lines) if line.startswith(identity + " =")]
        if len(matches) != 1:
            print(f"{name}: the manifest must name {identity} once, unquoted", file=sys.stderr)
            return 1
        dependency = tomllib.loads("x = " + lines[matches[0]].split("=", 1)[1])["x"]
        wanted = dependency if isinstance(dependency, str) else dependency.get("version")
        if wanted != version:
            print(f"{name}: the manifest asks for {wanted}, this checkout is {version}", file=sys.stderr)
            return 1
        lines[matches[0]] = f"{identity} = {{ path = {json.dumps(ROOT.as_posix())} }}"
        manifest.write_text("\n".join(lines) + "\n", encoding="utf-8")
        for command in ([mcpp, "build", "--strict"], [mcpp, "run"]):
            print(f"+ ({name}) {' '.join(command)}", flush=True)
            if subprocess.run(command, cwd=project).returncode != 0:
                return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
