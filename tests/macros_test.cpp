// The constants of <sqlite3.h> under sunrisepeak::mwrap::sqlite3::macros.
import sunrisepeak.mwrap.sqlite3;

#include <cstring>

namespace macros = sunrisepeak::mwrap::sqlite3::macros;

static_assert(macros::SQLITE_OK == 0 && macros::SQLITE_ROW == 100 && macros::SQLITE_DONE == 101);
static_assert(macros::SQLITE_IOERR_READ == (macros::SQLITE_IOERR | (1 << 8)));
static_assert(macros::SQLITE_VERSION_NUMBER == 3045003);
static_assert(macros::SQLITE_STATIC == nullptr);
static_assert(macros::SQLITE_TEXT == macros::SQLITE3_TEXT);

int main() {
    int failures = 0;
    failures += std::strcmp(macros::SQLITE_VERSION, sqlite3_libversion()) != 0;
    failures += std::strcmp(macros::SQLITE_SOURCE_ID, sqlite3_sourceid()) != 0;
    failures += sqlite3_libversion_number() != macros::SQLITE_VERSION_NUMBER;
    failures += macros::SQLITE_TRANSIENT != reinterpret_cast<sqlite3_destructor_type>(-1);
    failures += sqlite3_threadsafe() == 0;
    return failures;
}
