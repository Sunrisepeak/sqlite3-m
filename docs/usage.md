# Usage and API

`import sunrisepeak.mwrap.sqlite3;` makes the declarations of `<sqlite3.h>` available under their
upstream names; the [SQLite C interface](https://sqlite.org/c3ref/intro.html) is the reference.

| Upstream | Through the module |
|---|---|
| `#include <sqlite3.h>` | `import sunrisepeak.mwrap.sqlite3;` |
| `sqlite3_open_v2(...)`, `sqlite3_stmt`, ... | unchanged |
| `SQLITE_OK`, `SQLITE_OPEN_READWRITE`, ... | `sunrisepeak::mwrap::sqlite3::macros::SQLITE_OK`, ... |
| `SQLITE_TRANSIENT`, `SQLITE_STATIC` | constants of type `sqlite3_destructor_type` in the same namespace |

`using namespace sunrisepeak::mwrap::sqlite3::macros;` brings the constants into scope under the
spellings code written against the header uses.

## Compile options

The implementation is `compat.sqlite3` 3.45.3 with SQLite's default compile options. Every function
of the header is exported; a function that exists only under an option the build does not set
(`SQLITE_ENABLE_SNAPSHOT`, `SQLITE_ENABLE_PREUPDATE_HOOK`, `SQLITE_ENABLE_COLUMN_METADATA`,
`SQLITE_ENABLE_NORMALIZE`, `SQLITE_ENABLE_STMT_SCANSTATUS`, `SQLITE_ENABLE_UNLOCK_NOTIFY`, the
R*Tree and session extensions) is declared and fails to link when called.

## The export audit

`python3 tools/surface.py check sqlite3` reads `sqlite3.h` from the amalgamation that
`surface.toml` names (download checked against its SHA-256) through the C preprocessor and
requires every declared name to be exported by `src/sqlite3.cppm`, mapped by `src/macros.cppm`
or listed under `[skip]` with a reason. `python3 tools/surface.py list sqlite3` prints the names.
The tool is a copy of the one in [mcpplibs/mwrap](https://github.com/mcpplibs/mwrap).
