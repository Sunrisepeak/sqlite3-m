#!/usr/bin/env python3
"""Check the release coordinate, the provenance records and the bilingual entry pages.

    check_release.py               during CI
    check_release.py --tag <tag>   when a tag is pushed: the tag is mwrap-<version>
"""
import argparse
import hashlib
import json
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag")
    arguments = parser.parse_args()
    manifest = tomllib.loads((ROOT / "mcpp.toml").read_text(encoding="utf-8"))
    package = manifest["package"]
    # A personal wrapper: <owner>.mwrap, never the official mcpplibs.mwrap.
    assert re.fullmatch(r"[a-z][a-z0-9_-]*\.mwrap", package["namespace"]), package["namespace"]
    assert not package["namespace"].startswith("mcpplibs."), package["namespace"]
    upstream, version = package["metadata"]["mwrap"]["upstream-version"], package["version"]
    assert version == upstream or re.fullmatch(re.escape(upstream) + r"\.[1-9][0-9]*", version), (version, upstream)
    if arguments.tag:
        assert arguments.tag == "mwrap-" + version, (arguments.tag, version)
    assert package["license"] == "Apache-2.0", package["license"]
    assert "Apache License" in (ROOT / "LICENSE").read_text(encoding="utf-8")
    deployed = {entry["from"] for entry in manifest.get("runtime", {}).get("deploy", [])}
    assert {"LICENSE", "NOTICE"} <= deployed, deployed
    for document in json.loads((ROOT / "upstream/documents.json").read_text(encoding="utf-8"))["documents"]:
        path = Path(document["path"])
        assert path.parts[0] == "upstream" and ".." not in path.parts, path
        assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == document["sha256"], path
        assert path.as_posix() in deployed, f"{path} is not deployed"
    identity = f"{package['namespace']}.{package['name']}"
    for name, other in (("README.md", "README.zh.md"), ("README.zh.md", "README.md")):
        text = (ROOT / name).read_text(encoding="utf-8")
        assert len(text.splitlines()) <= 150, name
        assert f"]({other})" in "\n".join(text.splitlines()[:6]), name
        assert identity in text and version in text, name
        assert text.count("```") % 2 == 0, name
    print(f"{identity}@{version}")


if __name__ == "__main__":
    main()
