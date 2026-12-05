// A unit that includes <sqlite3.h> and imports the module: every #include comes before the
// first import (GCC refuses a header after an import that already declared its entities).
// The macros are the header's here; the module's types and functions are the same entities.
#include <sqlite3.h>
import sunrisepeak.mwrap.sqlite3;

int main() {
    sqlite3* db = nullptr;
    if (sqlite3_open(":memory:", &db) != SQLITE_OK) return 1;
    int value = 0;
    const int rc = sqlite3_exec(db, "SELECT 6 * 7", [](void* out, int, char** row, char**) {
        *static_cast<int*>(out) = row[0][0] == '4' && row[0][1] == '2';
        return 0;
    }, &value, nullptr);
    sqlite3_close(db);
    return rc == SQLITE_OK && value == 1 ? 0 : 1;
}
