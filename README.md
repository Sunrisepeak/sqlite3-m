# sqlite3-m

> SQLite, the embedded SQL database engine, through a C++23 module.

**English** · [简体中文](README.zh.md) · [Upstream](https://sqlite.org/) · [Releases](https://github.com/Sunrisepeak/sqlite3-m/releases) · [mcpp](https://github.com/mcpp-community/mcpp) · [Index](https://github.com/mcpplibs/mcpp-index) · [mwrap](https://github.com/mcpplibs/mwrap)

[![C++23](https://img.shields.io/badge/C%2B%2B-23-blue.svg)](https://en.cppreference.com/w/cpp/23)
[![License](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
[![mwrap](https://img.shields.io/badge/mwrap-third--party-blue)](https://github.com/mcpplibs/mwrap)
[![CI](https://github.com/Sunrisepeak/sqlite3-m/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Sunrisepeak/sqlite3-m/actions/workflows/ci.yml)

The upstream C API is unchanged: `sqlite3_open_v2`, `sqlite3_prepare_v2`, `sqlite3_stmt` are
the upstream globals. The implementation is `compat.sqlite3` 3.45.3, the amalgamation built
with its default options; this package adds the module and maps the 473 macros of `sqlite3.h`
(result codes, open flags, configuration verbs, `SQLITE_TRANSIENT`) to C++ constants. An audit
on every CI run checks that every public name of the header is exported or mapped.

This is a personal (third-party) wrapper under the `sunrisepeak.mwrap` namespace. The
[mwrap collection](https://github.com/mcpplibs/mwrap) lists it as a candidate: its `sqlite3`
feature presents it as `import mcpplibs.mwrap.sqlite3;`.

## Modules

- `import sunrisepeak.mwrap.sqlite3;`: the SQLite API, re-exporting the macro module below
- `import sunrisepeak.mwrap.sqlite3.macros;`: `SQLITE_OK`, `SQLITE_ROW`, `SQLITE_OPEN_*`, `SQLITE_TRANSIENT`, … in `sunrisepeak::mwrap::sqlite3::macros`

> More Modules API -> [Usage and API](docs/usage.md)

## Getting started

```toml
[dependencies]
sunrisepeak.mwrap.sqlite3 = { git = "https://github.com/Sunrisepeak/sqlite3-m.git", tag = "mwrap-3.45.3" }
```

```cpp
import std;
import sunrisepeak.mwrap.sqlite3;
using namespace sunrisepeak::mwrap::sqlite3::macros;

int main() {
    sqlite3* db = nullptr;
    sqlite3_open(":memory:", &db);
    sqlite3_exec(db, "CREATE TABLE t(x); INSERT INTO t VALUES (42)", nullptr, nullptr, nullptr);
    sqlite3_stmt* query = nullptr;
    sqlite3_prepare_v2(db, "SELECT x FROM t", -1, &query, nullptr);
    while (sqlite3_step(query) == SQLITE_ROW)
        std::println("{}", sqlite3_column_int(query, 0));
    sqlite3_finalize(query);
    sqlite3_close(db);
}
```

The package is not in mcpp-index yet, so it is used by its repository and release tag. Once it
is registered, the dependency is `sunrisepeak.mwrap.sqlite3 = "3.45.3"` and the default
template is `mcpp new app --template sunrisepeak.mwrap.sqlite3@3.45.3` (it creates a table in
an in-memory database and queries it).

## Macros

A named module cannot export a macro. Every macro of `sqlite3.h` that is a value is a constant
of the same name in `sunrisepeak::mwrap::sqlite3::macros`: integers keep their values,
`SQLITE_VERSION` and `SQLITE_SOURCE_ID` are `const char*`, `SQLITE_STATIC` is a `constexpr`
null destructor and `SQLITE_TRANSIENT` an `inline const` one (an integer cast to a pointer is not
a constant expression). The header has no function-like macro.

A unit that also includes `<sqlite3.h>` puts every `#include` before the first `import`.

## Version

The package version is the SQLite version, `3.45.3`, the last release of the 3.45 line that
Ubuntu 24.04 and the CPython installers ship. A wrapper fix appends a revision: `3.45.3.1`.

## License

The wrapper is [Apache-2.0](LICENSE) ([NOTICE](NOTICE)). SQLite is in the public domain: its
[license statement](upstream/sqlite3/LICENSE.md) and [README](upstream/sqlite3/README.md) are
retained in `upstream/sqlite3/`, and programs built with the package deploy them beside the
wrapper's license.
