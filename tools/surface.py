#!/usr/bin/env python3
"""The export audit: every public name of a library's headers is exported, mapped or excused.

    surface.py check <lib> [<lib> ...]     audit modules/<lib> against its upstream headers
    surface.py check --all
    surface.py list <lib>                  print the headers' names, one `<kind> <name>` per line (tab-separated)
    surface.py skeleton <lib> [<module>]   draft src/<lib>.cppm and src/macros.cppm from the headers

A library states what to read in modules/<lib>/surface.toml:

    headers  = ["cJSON-1.7.19/cJSON.h"]   # public headers, paths inside the upstream archive
    include  = ["cJSON-1.7.19"]           # include directories, inside the archive
    prefixes = ["cJSON", "CJSON_"]        # a public name starts with one of these
    defines  = []                         # what the build defines for a consumer
    [skip]                                # a name left out on purpose, and why
    CJSON_NESTING_LIMIT = "a build setting of cJSON.c, not part of the interface"

The archive is the one upstreams/<lib>/upstream.toml records (source and sha256), fetched into
target/upstreams/ and checked against the recorded SHA-256. For a library whose implementation
is another package (a certified third party), `upstream` in surface.toml names the archive
directly: upstream = { source = "...", sha256 = "..." }.

The headers are read through the C preprocessor ($CC, or cc): declarations come from `cc -E`
(only the lines of the listed headers), macros from `cc -E -dD`. A name is

- exported:  `export using ::<name>;` in modules/<lib>/src/**/*.cppm;
- mapped:    a macro defined as `<name> =` (a constant), `<type> <name>(...) {` (a function)
             or `using ...::<name>;` in modules/<lib>/src/macros.cppm, after `export module`;
- kept:      a macro defined in include/mwrap/<lib>/macros.hpp, or named on a
             `// kept: <name> ...` line there (one it gets by including an upstream header);
- excused:   listed under [skip] with a reason.

A name the module exports that the headers do not declare is reported too (a stale export).
"""

from __future__ import annotations

import hashlib
import io
import os
import re
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile
from pathlib import Path

import tomllib

# Self-contained, so a wrapper with its own repository can carry a copy: there the library is
# the repository (surface.toml at its root, units in src/), here it is modules/<lib>/.
ROOT = Path(__file__).resolve().parent.parent


def load_toml(path: Path) -> dict:
    with path.open("rb") as stream:
        return tomllib.load(stream)


def module_names() -> list[str]:
    directory = ROOT / "modules"
    return sorted(p.name for p in directory.iterdir() if p.is_dir()) if directory.is_dir() else []


def library_dir(lib: str) -> Path:
    """modules/<lib> in the collection; the repository itself for a wrapper of its own."""
    inside = ROOT / "modules" / lib
    return inside if inside.is_dir() or not (ROOT / "surface.toml").is_file() else ROOT


IDENT = re.compile(r"[A-Za-z_]\w*")
NOISE = re.compile(r"\b(?:__extension__|__cdecl|__stdcall|__fastcall|__restrict|__inline|__inline__|"
                   r"__forceinline|_Noreturn|__asm__)\b")


# ---------------------------------------------------------------------------- the archive

def fetch(source: str, sha256: str) -> Path:
    """The upstream archive, unpacked under target/upstreams/<sha256>/ (once)."""
    directory = ROOT / "target" / "upstreams" / sha256
    done = directory / ".unpacked"
    if done.is_file():
        return directory
    with urllib.request.urlopen(source, timeout=120) as response:
        data = response.read()
    digest = hashlib.sha256(data).hexdigest()
    if digest != sha256:
        raise SystemExit(f"{source}: SHA-256 is {digest}, the record says {sha256}")
    directory.mkdir(parents=True, exist_ok=True)
    if source.endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            for member in archive.infolist():
                target = (directory / member.filename).resolve()
                if not str(target).startswith(str(directory.resolve())):
                    raise SystemExit(f"{source}: {member.filename} leaves the archive")
            archive.extractall(directory)
    else:
        with tarfile.open(fileobj=io.BytesIO(data)) as archive:
            archive.extractall(directory, filter="data")
    done.write_text(source + "\n", encoding="utf-8")
    return directory


def archive_of(lib: str, config: dict) -> Path:
    record = config.get("upstream")
    if record is None:
        record = load_toml(ROOT / "upstreams" / lib / "upstream.toml")
    if not record.get("sha256"):
        raise SystemExit(f"{lib}: the upstream record names no archive sha256 to read the headers from")
    return fetch(record["source"], record["sha256"])


# ---------------------------------------------------------------------------- the headers

def preprocess(archive: Path, config: dict, *extra: str) -> str:
    headers = [archive / h for h in config["headers"]]
    for header in headers:
        if not header.is_file():
            raise SystemExit(f"{header.relative_to(archive)}: not in the upstream archive")
    with tempfile.TemporaryDirectory() as scratch:
        unit = Path(scratch) / "surface.c"
        unit.write_text("".join(f'#include "{h.as_posix()}"\n' for h in headers), encoding="utf-8")
        command = [os.environ.get("CC", "cc"), "-E", "-x", "c", "-std=c11", *extra]
        command += [f"-I{archive / i}" for i in config.get("include", [])]
        command += [f"-D{d}" for d in config.get("defines", [])]
        command.append(str(unit))
        result = subprocess.run(command, capture_output=True, text=True)
        if result.returncode != 0:
            raise SystemExit(f"the preprocessor failed on {', '.join(config['headers'])}:\n{result.stderr}")
        return result.stdout


def own_lines(text: str, archive: Path, config: dict) -> list[str]:
    """The lines that come from the library's own headers (the directories of `headers`)."""
    roots = {str((archive / h).parent.resolve()) for h in config["headers"]}
    keep, lines = False, []
    for line in text.splitlines():
        marker = re.match(r'#\s*(?:line\s+)?\d+\s+"([^"]*)"', line)
        if marker:
            path = marker.group(1)
            keep = any(str(Path(path).resolve()).startswith(root) for root in roots) if path[:1] != "<" else False
            continue
        if keep:
            lines.append(line)
    return lines


def strip_attributes(text: str) -> str:
    for keyword in ("__attribute__", "__declspec", "__asm__", "__asm"):
        while True:
            start = text.find(keyword)
            if start < 0:
                break
            open_ = text.find("(", start)
            depth, end = 0, open_
            for end in range(open_, len(text)):
                depth += {"(": 1, ")": -1}.get(text[end], 0)
                if depth == 0:
                    break
            text = text[:start] + " " + text[end + 1:]
    return NOISE.sub(" ", text)


def statements(text: str) -> list[str]:
    """Top-level declarations: split at `;` outside braces, and after a function body."""
    out, depth, current = [], 0, []
    for char in text:
        current.append(char)
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                head = "".join(current).split("{", 1)[0].rstrip()
                if head.endswith(")") and not head.lstrip().startswith(("typedef", "struct", "enum", "union")):
                    out.append("".join(current))
                    current = []
        elif char == ";" and depth == 0:
            out.append("".join(current))
            current = []
    return [s.strip() for s in out if s.strip()]


def declared(statement: str) -> list[tuple[str, str]]:
    names: list[tuple[str, str]] = []
    body_match = re.search(r"\b(struct|union|enum)\s*(\w+)?\s*\{", statement)
    if body_match:
        kind, tag = body_match.group(1), body_match.group(2)
        if tag:
            names.append((kind, tag))
        open_ = statement.index("{", body_match.start())
        depth, close = 0, open_
        for close in range(open_, len(statement)):
            depth += {"{": 1, "}": -1}.get(statement[close], 0)
            if depth == 0:
                break
        if kind == "enum":
            for item in statement[open_ + 1:close].split(","):
                found = IDENT.match(item.strip())
                if found:
                    names.append(("enumerator", found.group(0)))
        rest = statement[close + 1:].rstrip(";")
        if statement.lstrip().startswith("typedef"):
            for alias in rest.split(","):
                found = IDENT.findall(alias)
                if found:
                    names.append(("typedef", found[-1]))
        return names
    flat = " ".join(statement.rstrip(";").split())
    if flat.startswith("typedef"):
        pointer = re.search(r"\(\s*\*\s*(\w+)\s*\)", flat)
        if pointer:
            return [("typedef", pointer.group(1))]
        function = re.search(r"(\w+)\s*\([^()]*\)\s*$", flat)
        if function and not re.search(r"\b(struct|union|enum)\s+\w+\s*$", flat.split("(")[0]):
            return [("typedef", function.group(1))]
        return [("typedef", IDENT.findall(flat)[-1])]
    tag = re.fullmatch(r"(?:extern\s+)?(struct|union|enum)\s+(\w+)", flat)
    if tag:
        return [(tag.group(1), tag.group(2))]
    if "(" in flat:
        found = IDENT.findall(flat.split("(", 1)[0])
        return [("function", found[-1])] if found else []
    found = IDENT.findall(re.split(r"[\[=]", flat, maxsplit=1)[0])
    return [("variable", found[-1])] if found else []


def header_names(archive: Path, config: dict) -> dict[str, str]:
    prefixes = tuple(config["prefixes"])
    text = "\n".join(own_lines(preprocess(archive, config), archive, config))
    names: dict[str, str] = {}
    for statement in statements(strip_attributes(text)):
        for kind, name in declared(statement):
            if name.startswith(prefixes):
                names.setdefault(name, kind)
    defines = preprocess(archive, config, "-dD")
    roots = {str((archive / h).parent.resolve()) for h in config["headers"]}
    keep = False
    for line in defines.splitlines():
        marker = re.match(r'#\s*\d+\s+"([^"]*)"', line)
        if marker:
            keep = marker.group(1)[:1] != "<" and any(
                str(Path(marker.group(1)).resolve()).startswith(r) for r in roots)
            continue
        found = re.match(r"#define\s+(\w+)(\()?\s*(.*)$", line)
        if keep and found and found.group(1).startswith(prefixes):
            name, function, value = found.groups()
            if function:
                names.setdefault(name, "function-macro")
            elif value.strip():
                names.setdefault(name, "macro")
    return names


# ---------------------------------------------------------------------------- the module

def module_side(lib: str) -> tuple[set[str], set[str], set[str]]:
    directory = library_dir(lib)
    exported: set[str] = set()
    for unit in sorted((directory / "src").rglob("*.cppm")):
        exported |= set(re.findall(r"export\s+using\s+::(\w+)\s*;", unit.read_text(encoding="utf-8")))
    mapped: set[str] = set()
    macros = directory / "src" / "macros.cppm"
    if macros.is_file():
        purview = macros.read_text(encoding="utf-8").split("export module", 1)[-1]
        mapped |= set(re.findall(r"\b(\w+)\s*=", purview))
        # a function definition: `<return type> <name>(<parameters>) {`, not a call inside one
        mapped |= set(re.findall(r"^\s*(?:(?:inline|constexpr|static)\s+)*[\w:*&<> ]*?[\w*&>]\s+[*&]*(\w+)\s*\([^;{]*\)\s*(?:noexcept\s*)?\{",
                                 purview, flags=re.M))
        mapped |= set(re.findall(r"using\s+[\w:]*::(\w+)\s*;", purview))
    kept: set[str] = set()
    side = ROOT / "include" / "mwrap" / lib / "macros.hpp"
    if side.is_file():
        text = side.read_text(encoding="utf-8")
        kept |= set(re.findall(r"#\s*define\s+(\w+)", text))
        for line in re.findall(r"^//\s*kept:\s*(.+)$", text, flags=re.M):
            kept |= set(line.split())
    return exported, mapped, kept


def check(lib: str) -> list[str]:
    config_path = library_dir(lib) / "surface.toml"
    if not config_path.is_file():
        return [f"{config_path.relative_to(ROOT)} is missing"]
    config = load_toml(config_path)
    names = header_names(archive_of(lib, config), config)
    skip = config.get("skip", {})
    exported, mapped, kept = module_side(lib)
    problems = []
    missing = sorted(n for n, k in names.items()
                     if n not in skip and (n not in exported if "macro" not in k else n not in mapped | kept))
    if missing:
        problems.append(f"{lib}: not exported, mapped, kept or skipped: {', '.join(missing)}")
    stale = sorted(exported - set(names) - set(config.get("extra", [])))
    if stale:
        problems.append(f"{lib}: exported but not declared by the headers: {', '.join(stale)}")
    unknown = sorted(set(skip) - set(names))
    if unknown:
        problems.append(f"{lib}: [skip] names what the headers do not declare: {', '.join(unknown)}")
    if not problems:
        counts = {}
        for kind in names.values():
            counts[kind] = counts.get(kind, 0) + 1
        summary = ", ".join(f"{v} {k}s" for k, v in sorted(counts.items()))
        print(f"{lib}: {len(names)} names ({summary}); {len(skip)} skipped")
    return problems


SKELETON_KINDS = (("types", ("typedef", "struct", "union", "enum")), ("enumerators", ("enumerator",)),
                  ("functions", ("function",)), ("variables", ("variable",)))


def skeleton(lib: str, module: str) -> int:
    """Draft src/<lib>.cppm and src/macros.cppm from the headers, for a library that has neither."""
    directory = library_dir(lib)
    config = load_toml(directory / "surface.toml")
    names = header_names(archive_of(lib, config), config)
    skip = config.get("skip", {})
    root, macros = directory / "src" / f"{lib}.cppm", directory / "src" / "macros.cppm"
    for unit in (root, macros):
        if unit.exists():
            print(f"{unit.relative_to(ROOT)} exists; the skeleton writes only missing units", file=sys.stderr)
            return 1
    includes = "".join(f"#include <{Path(h).name}>\n" for h in config["headers"])
    namespace = module.replace(".", "::")
    lines = [f"// {module} — <one line: the library, as a C++ module>. Every exported name is the",
             "// upstream global, unchanged; the macros are in the .macros module, re-exported here.",
             "module;", includes.rstrip("\n"), "", f"export module {module};", "",
             f"export import {module}.macros;"]
    for title, kinds in SKELETON_KINDS:
        chosen = sorted(n for n, k in names.items() if k in kinds and n not in skip)
        if chosen:
            lines += ["", f"// {title}", *(f"export using ::{n};" for n in chosen)]
    root.parent.mkdir(parents=True, exist_ok=True)
    root.write_text("\n".join(lines) + "\n", encoding="utf-8")

    constants = sorted(n for n, k in names.items() if k == "macro" and n not in skip)
    functions = sorted(n for n, k in names.items() if k == "function-macro" and n not in skip)
    capture = f"mwrap_{lib}_capture"
    lines = [f"// {module}.macros — the macros of the headers that are values or computations, under",
             f"// their original names in {namespace}::macros (a named module cannot export a macro).",
             "// Review every line: a macro that is not a constant expression needs `inline const`, one",
             "// that is not a value at all moves to [skip] in surface.toml with its reason.",
             "module;", includes.rstrip("\n"), "", f"namespace {capture} {{",
             *(f"inline constexpr auto value_{n} = ({n});" for n in constants), f"}}  // namespace {capture}", "",
             *(f"#undef {n}" for n in constants), "", f"export module {module}.macros;", "",
             f"export namespace {namespace}::macros {{",
             *(f"inline constexpr auto {n} = {capture}::value_{n};" for n in constants)]
    if functions:
        lines += ["", "// Function-like macros: map each to a function (each argument evaluated once), or keep",
                  f"// it in include/mwrap/{lib}/macros.hpp, or skip it with its reason:",
                  *(f"//   {n}" for n in functions)]
    lines += [f"}}  // namespace {namespace}::macros"]
    macros.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {root.relative_to(ROOT)} and {macros.relative_to(ROOT)}")
    return 0


def main() -> int:
    arguments = sys.argv[1:]
    if len(arguments) >= 2 and arguments[0] == "list":
        config = load_toml(library_dir(arguments[1]) / "surface.toml")
        for name, kind in sorted(header_names(archive_of(arguments[1], config), config).items(),
                                 key=lambda item: (item[1], item[0])):
            print(f"{kind}\t{name}")
        return 0
    if len(arguments) >= 2 and arguments[0] == "check":
        wanted = arguments[1:]
        if wanted == ["--all"]:
            wanted = [m for m in module_names() if (library_dir(m) / "surface.toml").is_file()]
        problems = [p for lib in wanted for p in check(lib)]
        for problem in problems:
            print(f"error: {problem}", file=sys.stderr)
        return 1 if problems else 0
    if len(arguments) >= 2 and arguments[0] == "skeleton":
        return skeleton(arguments[1], arguments[2] if len(arguments) > 2 else f"mcpplibs.mwrap.{arguments[1]}")
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
