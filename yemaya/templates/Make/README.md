# The C/C++ build master (`Make/`)

This directory is the **single source of truth** for C/C++ builds in Yemaya.
It ships inside the `yemaya` package (`yemaya/templates/Make/`) and is copied
into every build scratch automatically — a workspace never carries its own
`Make/` copy.

## Files

| File | Purpose |
|------|---------|
| `Makefile` | The "master" Makefile. Project Makefiles are thin wrappers that delegate their targets to it through `$(MAKE_CMD)`. |
| `setup` | POSIX shell script (bash, **LF line endings**). Initializes a build session: `REGISTER_SIZE`, `DEBUG`, `SUBDIR`, `MAKE_CMD`, `MAKE_PE_LIBS`, and extends `PATH` / `LD_LIBRARY_PATH` with every sub-directory that contains a `Makefile`. Modes: `debug` / `nodebug` (initialize), `make <target>` (run `<target>` in each sub-directory that has a `Makefile`). |
| `setup.bat` | Legacy Windows-native (cmd) equivalent. **Not used** by Yemaya's build path, which always runs `setup` under a POSIX shell. |
| `include/declare.h` | Visibility macros `__PUBLIC__` / `__PRIVATE__` used by the generated public headers. |

## How a project builds

A project keeps one small `Makefile` (and optionally a `test/Makefile`) that
declares its targets and delegates the actual work to the master:

```make
.PHONY: clean calc.so
calc.so:
	$(MAKE_CMD) calc.so "SRC=main.c calc_ops.c" "MANIFEST=calc_ops.h"
clean:
	$(MAKE_CMD) clean
```

`setup` defines `MAKE_CMD` as:

```
make --no-print-directory -f <Make>/Makefile "TARGET_DEPS=$^"
```

so every prerequisite listed in a project rule is forwarded to the master as
`TARGET_DEPS`.

## Session variables (exported by `setup`)

| Variable | Values | Effect |
|----------|--------|--------|
| `REGISTER_SIZE` | `32`, `64` (default: host architecture) | `-m32`/`-m64` and the `64`/`32` suffix of all binaries. |
| `DEBUG` | `yes`, `no` | `debug/bin` + `-g -D_DEBUG`, vs `bin` + `-O2 -Wl,-s`. |
| `SUBDIR` | `debug/bin`, `bin` | Output directory appended to `PATH` / `LD_LIBRARY_PATH`. |
| `MAKE_CMD` | — | The delegation command (see above). |
| `MAKE_PE_LIBS` | `yes` (unset otherwise) | Set when `gcc -dumpmachine` reports MinGW / w64 / Cygwin. Makes the master emit a `.a` companion for `.so` DLLs: MinGW `ld` resolves `-l<name>` through that companion, while a native-Windows `.dll` links directly (auto-import, no companion needed). No-op on native Linux. |

## `TARGET_DEPS` — the single dependency contract

The prerequisites of a project target are interpreted by the master:

- paths containing `include/` → added to the include path (`-I<dir>`);
- paths containing `/bin/` → added to the library search path (`-L<dir>`);
- `*.so` / `*.dll` → linked as `-l<name><bits>` **and** (re)built in their own
  directory first (`make -C <dir> <name>`);
- `*.a` → linked as `-l<name><bits><suffix>` where the suffix is `x` on POSIX
  and `w` on Windows (matching the master's object/archive naming);
- `*.h` → header dependencies of the final link.

> **Breaking change (2026):** the legacy `IDIR` / `LDIR` variables and the
> implicit `Common` build are **gone**. `TARGET_DEPS` is the only way to
> express dependencies. Project Makefiles that used `IDIR=` / `LDIR=` must be
> migrated to plain prerequisites.

## Outputs

| Mode | Binaries | Objects |
|------|----------|---------|
| `DEBUG=yes` | `debug/bin/` | `debug/tmp/` |
| `DEBUG=no` | `bin/` | `tmp/` |

Naming: `calc64.exe` (executable), `libcalc64.so` / `libcalc64.dll` (shared
library), `libcalc64.a` (static archive). On MinGW, a shared library also gets
a `libcalc64.so.a` companion (a PE file named `.a`, accepted by `ld`).

## Public headers (`MANIFEST`)

`MANIFEST=hdr1.h hdr2.h` tells the master to generate `include/<hdr>.h` from
`src/<hdr>.h`, wrapped with:

- `#define __OWNER__ <hash>` — 32-bit MD5 hash of the target base name;
- `#include <declare.h>` — provides `__PUBLIC__` / `__PRIVATE__`.

`__TARGET__` is defined on the compile line. `declare.h` switches `__PUBLIC__`
between *export* (`dllexport` / `visibility("default")`) when
`__OWNER__ == __TARGET__` (building the library itself) and *import*
(`dllimport` / plain) when consuming it from elsewhere. `src/` stays private
to each project; `include/` is the public surface. When a `TARGET_DEPS` header
is missing locally, the generic `%.h` rule copies it from the other project's
`src/` (`../proj/src/h.h` → `include/h.h`).

## Master history (header of `Makefile`)

- **01/05/2005** — created: general compilation rules for Linux and Windows.
- **14/11/2026** — `MANIFEST` public headers with `__TARGET__` / `__OWNER__`
  (MD5); public headers moved to `include/` (per project); `SRC` optional
  (defaults to all of `src/`).
- **16/11/2026** — cross-project public headers are copied from the other
  project's `src/` when missing; cleaned up automatically after the build.

## Using it with Yemaya

For every build step, the `c-master` adapter runs, in a fresh POSIX shell inside
the scratch directory:

```sh
source Make/setup nodebug   # or: debug
make <target>
```

`Make/` is copied from the package template into the scratch at build time —
there is nothing to install in your workspace.
