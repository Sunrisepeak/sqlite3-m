# sqlite3-m

> 以 C++23 模块使用嵌入式 SQL 数据库引擎 SQLite。

[English](README.md) · **简体中文** · [上游](https://sqlite.org/) · [发布](https://github.com/Sunrisepeak/sqlite3-m/releases) · [mcpp](https://github.com/mcpp-community/mcpp) · [索引](https://github.com/mcpplibs/mcpp-index) · [mwrap](https://github.com/mcpplibs/mwrap)

[![C++23](https://img.shields.io/badge/C%2B%2B-23-blue.svg)](https://en.cppreference.com/w/cpp/23)
[![License](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
[![mwrap](https://img.shields.io/badge/mwrap-third--party-blue)](https://github.com/mcpplibs/mwrap)
[![CI](https://github.com/Sunrisepeak/sqlite3-m/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Sunrisepeak/sqlite3-m/actions/workflows/ci.yml)

上游 C API 不变：`sqlite3_open_v2`、`sqlite3_prepare_v2`、`sqlite3_stmt` 都是上游的全局名字。
实现是 `compat.sqlite3` 3.45.3，即以默认选项构建的 amalgamation；本包提供模块，并把 `sqlite3.h`
的 473 个宏（返回码、打开标志、配置项、`SQLITE_TRANSIENT`）映射为 C++ 常量。每次 CI 都审计头文件的
每个公共名字是否已导出或已映射。

这是 `sunrisepeak.mwrap` 命名空间下的个人（第三方）封装。[mwrap 集合](https://github.com/mcpplibs/mwrap)
把它列为候选：集合的 `sqlite3` feature 以 `import mcpplibs.mwrap.sqlite3;` 提供它。

## 模块

- `import sunrisepeak.mwrap.sqlite3;`：SQLite API，并重导出下面的宏模块
- `import sunrisepeak.mwrap.sqlite3.macros;`：`sunrisepeak::mwrap::sqlite3::macros` 中的 `SQLITE_OK`、`SQLITE_ROW`、`SQLITE_OPEN_*`、`SQLITE_TRANSIENT` 等

> 更多模块 API -> [用法与 API](docs/usage.md)

## 快速开始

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

本包还没有登记到 mcpp-index，所以按仓库和发布 tag 使用。登记之后，依赖写作
`sunrisepeak.mwrap.sqlite3 = "3.45.3"`，默认模板是 `mcpp new app --template sunrisepeak.mwrap.sqlite3@3.45.3`
（在内存数据库里建表并查询）。

## 宏

具名模块不能导出宏。`sqlite3.h` 中每个表示值的宏，都是 `sunrisepeak::mwrap::sqlite3::macros` 中的同名常量：
整数保持原值，`SQLITE_VERSION` 和 `SQLITE_SOURCE_ID` 是 `const char*`，`SQLITE_STATIC` 是 `constexpr`
空析构函数指针，`SQLITE_TRANSIENT` 是 `inline const`（整数转指针不是常量表达式）。头文件没有函数式宏。

同时 `#include <sqlite3.h>` 的翻译单元，要把所有 `#include` 放在第一个 `import` 之前。

## 版本

包版本就是 SQLite 版本 `3.45.3`，即 Ubuntu 24.04 和 CPython 安装包所用的 3.45 系列的最后一个版本。
封装自身的修复追加修订号：`3.45.3.1`。

## 许可证

封装为 [Apache-2.0](LICENSE)（[NOTICE](NOTICE)）。SQLite 属于公有领域：其[许可声明](upstream/sqlite3/LICENSE.md)
和 [README](upstream/sqlite3/README.md) 原样保留在 `upstream/sqlite3/`，用本包构建的程序会把它们与封装的许可证一起部署。
