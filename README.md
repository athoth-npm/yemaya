# yemaya

> **yemaya** — a goal-oriented, multi-agent pipeline that builds a project in an
> isolated scratch space, runs its test suites, and (when you allow it) has an LLM
> review the code, fix defects, and re-test — until a goal is reached.

Agnostic by design: it works across build **adapters** (C/C++ + the bundled
`Make/` master, plus `js-node`, `js-npm`, `python-stdlib`) and **VCS**
backends (SVN, Git).

---

## What it does

```
                ┌─────────────────────────────────────────────┐
                │                 yemaya run                  │
                └─────────────────────────────────────────────┘
   ┌────────────┐   ┌────────────┐   ┌────────────┐   ┌────────────┐
   │  baseline  │ → │   review   │ → │    fix     │ → │  re-test   │
   │ build+test │   │  (LLM)     │   │  (LLM)     │   │  (scratch) │
   └────────────┘   └────────────┘   └────────────┘   └────────────┘
         ↑                                                      │
         └────────────────── loop until goal / stop ────────────┘
```

Each iteration: build in a fresh scratch → run tests → LLM reviews the sources +
failures + warnings against the goal → LLM produces a patch for the first blocking
defect → a **gate** (human or auto) approves it → apply + re-test. It stops when the
goal is met, no actionable defect remains, it converges, or `--max-it` is reached.

## Highlights

- **Zero third-party Python dependencies.** Pure standard library. Requires
  **Python ≥ 3.10** (for `tomllib`).
- **Modular.** The base carries the CLI, config, adapters, scratch and build/test.
  Components register into it through entry-point groups: `yemaya.commands` (the
  `run` command, from **`yemaya-agents`** — `pip install yemaya[agents]`) and
  `yemaya.adapters` (build/test adapters, e.g. future `yemaya-html` / `yemaya-php` /
  `yemaya-asm` components).
- **Isolated builds.** Every build runs in a throwaway scratch (generated
  `bin/`, `tmp/`, `include/` are never copied in), so a stale binary can never
  mask a fresh rebuild.
- **Goal-driven LLM loop** with a human **gate** on every patch by default
  (`--auto-approve` to bypass), and `--dry-run` (no VCS commit).
- **Observable.** Every step is traced (`[yemaya] build [i/n] …`, `test [i/n] …`,
  return codes), and each `run` appends a JSON journal.
- **Cross-platform builds** for **Linux** and **windows/POSIX** (MSYS2 / WSL).

---

## Installation

### From PyPI / GitHub

```bash
pip install yemaya
# add the LLM loop component (the `run` command):
pip install "yemaya[agents]"
# or, straight from a git remote:
pip install "git+https://github.com/athoth-npm/yemaya.git"
```

### From a local checkout (editable)

```bash
git clone https://github.com/athoth-npm/yemaya.git
cd yemaya
pip install -e .
```

You then have a `yemaya` command on your `PATH`.

> The C/C++ build master is a **standalone repo** (`yemaya-make` — clone it
> **as `Make/`**), not part of the yemaya package: it compiles C/C++ with or
> without yemaya. Clone it where you want, then register it with its one-time
> installer (`install.sh` / `install.bat`, or `pip install yemaya-make` +
> `yemaya-make install`) — see the build contract below.

> **No pip?** You can also run it in place:
> `PYTHONPATH=/path/to/yemaya python3 -m yemaya <command> --project <name>`

### System dependencies (for the C/C++ adapters `c-master` and `c-make`)

| Need | Linux | windows/POSIX |
|---|---|---|
| Build tool | `make` (GNU) | MSYS2 `make` |
| Compiler | `gcc` / `g++` | MSYS2 MinGW `gcc` |
| Shell | `bash` | MSYS2 `bash` |
| Misc | `gawk` (`strtonum`), `md5sum` | MSYS2 `gawk`, `md5sum` |
| VCS | `svn` and/or `git` | `svn` and/or `git` |
| LLM | an OpenAI-compatible endpoint (for `run` / `check`) | same |

Install **MSYS2** on Windows and `pacman -S make mingw-w64-x86_64-gcc` (plus the
coreutils) to get the windows/POSIX toolchain. yemaya auto-detects the MSYS2 root
(`C:\msys64`, `C:\msys32`, …) and uses a **coherent** bash+make pair from it.

The generic `c-make` adapter (a project with its own Makefile) needs only `make` + `gcc`; `bash`, `gawk` and `md5sum` are required by the `c-master` adapter (the `Make/` build master).

---

## Configuration

Two TOML files, under the **Yemaya home** directory. Default home (no
`YEMAYA_HOME` set):

| OS | Home directory |
|---|---|
| Linux / macOS | `$HOME/.yemaya` |
| Windows | `%USERPROFILE%\.yemaya` |

Override it with the `YEMAYA_HOME` environment variable (any path).

### Global — `<home>/.yemaya/config.toml`

```toml
workspace = "/home/user/share/Projects/work"   # root that contains the projects
build_on  = "local"        # "local" = build on the machine running yemaya
                           # "linux" = legacy: tar the scratch over SSH to [remote].host

[llm]
base_url = "http://192.0.2.10:8000/v1"   # any OpenAI-compatible endpoint
key      = "sk-your-api-key"
model    = ""               # empty = auto-discovered via /v1/models

[remote]                    # ignored when build_on = "local"
host    = "build-host.example"
scratch = "/tmp/yemaya_scratch"

[scratch]
root = ""                   # empty = system temp dir (LOCAL disk by default)

[make]
home = ""                   # empty = resolve from YEMAYA_MAKE_HOME / MAKE_CMD
                           # (set once by the Make repo install.sh / install.bat)
```

> **Windows note.** The home directory is `%USERPROFILE%\.yemaya` there. Set
> `YEMAYA_HOME` to relocate it. Keep the **scratch** root on a **local** disk:
> PE executables built on a *network/mounted* drive (e.g. `U:\`) often cannot be
> executed there ("Permission denied"), while they run fine from a local path.

### Project — `<home>/.yemaya/projets/<name>.toml`

```toml
name    = "calc"
path    = "calc"               # directory under the workspace
adapter = "c-master"          # c-master | c-make | js-node | js-npm | python-stdlib
vcs     = "none"               # svn | git | none
shared  = false                # true = extra VCS gate for shared files

[build]
mode          = "debug"        # "debug" | "nodebug"
bits          = 64             # 32 | 64
steps         = [ ["calc","calc.so"], ["calc/test","test"] ]
test_bindir   = "calc/test/debug/bin"
test_binaries = [ "test_calc" ]

[test]
suites = [ "test/src/test_calc.c" ]

[agents]
max_retries = 2
```

> **`steps` is the field to align with the project's real Makefile.** Each entry is
> `[dir, make-target]` (dir relative to the workspace root). For `calc` the library
> target builds first, then the test module in the same shell session.

---

## The build contract (`Make/` + `TARGET_DEPS` + `MAKE_CMD`)

The C/C++ adapter drives a **frozen master Makefile** that lives **where you
put it**: the standalone `Make/` repo. yemaya **references** it, never embeds
it: `c-master` locates it in this order — `YEMAYA_MAKE_HOME` environment
variable, then `[make] home` in the global config (written once by the Make
repo install.sh / install.bat), then `MAKE_CMD` (if you already sourced
`Make/setup`) — and the scratch copies it into every build; each build step
then runs in its own fresh POSIX shell:

```
source Make/setup <mode> && make <target>
```

(`Make/setup.bat` exists for legacy native-Windows sessions; it is **not** used
by yemaya's build path.) The contract:

1. `Make/setup <mode>` **exports** a session variable:
   ```sh
   export MAKE_CMD="@make --no-print-directory -f <Make>/Makefile \"TARGET_DEPS=$^\""
   ```
   `$^` is **not** a bash parameter — bash leaves it literal, so make expands it as
   the automatic "prerequisites" variable inside each recipe.
2. Each project **Makefile** delegates to the master via `$(MAKE_CMD)`:
   ```make
   calc.so:
   	$(MAKE_CMD) calc.so "SRC=main.c calc_ops.c" "MANIFEST=calc_ops.h"
   ```
3. The master turns `TARGET_DEPS` into compiler/linker flags:
   - `include/*.h` deps → `-I…` (and copies external headers `…/src/*.h` → `…/include/*.h`)
   - `…/bin/*.so` deps → `-L…` + `-l<name><bits>` (and builds the dependency project first)
   - generates a public header in `include/` with a computed `__OWNER__` (MD5)
   - emits artifacts `bin/<name><bits>` and `bin/lib<name><bits>.so`

> **Breaking change (2026):** the legacy `IDIR` / `LDIR` variables and the
> implicit `Common` build are gone from the master. `TARGET_DEPS` (plain
> prerequisites) is the only dependency contract. Full reference: the master's
> own README (the Make repo: `README.md` / `README.fr.md`).

Because the variable is a **session** export, each build step runs in its own shell
(`source Make/setup <mode> && … && make <target>`). The name is **`MAKE_CMD`** (not
`MAKE`) on purpose: it is self-documenting and does **not** clobber make's built-in
`$(MAKE)` variable (which the master still uses for its own sub-directory recursion).

> **windows/POSIX:** the `.so` files gcc produces are PE DLLs, and MinGW's `ld`
> resolves `-l<name>` only against an import library. The master therefore emits a
> companion `lib<name><bits>.a` next to each `.so` (gated on `MAKE_PE_LIBS`, a no-op
> on native Linux).

---

## Commands

Run `yemaya --help` for the full option list.

| Command | LLM? | Purpose |
|---|---|---|
| `init` | no | Interactive onboarding of a **new** project: writes `~/.yemaya/projets/<name>.toml` and a technical section in the project's `AGENTS.md` (adapter + VCS, with sensible defaults). |
| `check --project X` | probe only | Validate the environment: workspace, project dir, `AGENTS.md`, adapter, VCS, LLM (served model), SSH. Diagnostic — no build. |
| `build-test --project X` | **no** | Build in a fresh scratch + run the test suites. Prints the log, a JSON `{results, summary, failures}` and the result line (localized: `RESULTAT : VERT/ROUGE` on a French OS, `RESULT : GREEN/RED` otherwise; force with `YEMAYA_LANG=fr|en`). Exit code `0`/`1`. |
| `run --project X` | **yes** | The full goal-oriented cycle (baseline → review → fix → gate → re-test). **Provided by the `yemaya-agents` component** (install with `pip install yemaya[agents]`). |

### Examples

```bash
# Onboard a new project (interactive)
yemaya init

# Diagnose the environment
yemaya check --project calc

# Build + test only (no LLM) — the fastest way to see VERT/ROUGE
yemaya build-test --project calc

# Full LLM cycle: stop when there are no more critical bugs, no commit
yemaya run --project calc --max-it 5 --goal-type zero_critical_bugs --dry-run

# Verify a specific feature, restricted to some files, auto-approving patches
yemaya run --project calc --goal-type feature_verified --feature "ops" \
     --file src/calc_ops.c --severity critical --auto-approve
```

`run` options: `--max-it` (iterations), `--goal-type {zero_critical_bugs,
feature_verified}`, `--feature` (required for `feature_verified`), `--severity`
(repeatable, default `critical`), `--file` (repeatable, restricts the analysis
scope), `--dry-run` / `--no-dry-run` (VCS commit), `--auto-approve` (skip the gate),
`--non-interactive` (no wizard).

**Stop reasons:** goal reached · no actionable defect · convergence (a handled
defect reappears) · `max-it` reached.

---

## Platforms

- **Linux** (reference): native `make` + `gcc` + `bash`. Validated end-to-end.
- **windows/POSIX** (MSYS2 / WSL): yemaya auto-detects the MSYS2 root and runs a
  **coherent** bash+make pair from it. The master's POSIX branch is forced
  (`OS` cleared in the child shell) so `.so`/`.exe` artifacts are produced by the
  POSIX toolchain, and a companion `.a` is emitted for PE DLL linking.

> The **native-Windows** path (make without a POSIX shell) is a documented fallback
> only; it does not propagate `MAKE_CMD`, so a full build is not expected there.
> Use MSYS2 or WSL on Windows.

---

## Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `make <target>` → "No rule to make target" | `steps` in the project TOML don't match the real Makefile targets. Align them. |
| `$(MAKE_CMD)` empty in a recipe / `X: command not found` | Crossed MSYS runtime (e.g. Git Bash driving an MSYS2 `make`). yemaya now auto-selects a coherent MSYS2 bash; if you drive it manually, use the same runtime for bash and make. |
| `Cannot create temporary file in C:\WINDOWS\` (MSYS2 gcc) | Set `TMPDIR`/`TMP`/`TEMP` to a writable local dir (e.g. `/tmp`). |
| `ld: cannot find -l<name>` (MSYS2) | The companion `.a` is missing — ensure the master's `PE_LIB_COPY` ran (MinGW detected via `gcc -dumpmachine`). |
| Test binary `Permission denied` on a mounted/network drive | PE executables can't run from a network share. Keep the scratch root on a **local** disk (`[scratch] root`). |
| `llm : ECHOUE` in `check` | Wrong `base_url`/`key`, or the endpoint is down. `build-test` does not need the LLM. |
| `build-test` is slow/silent on Windows | Cold imports + scratch copy over a network share are slow; allow generous timeouts. The scratch copy is the dominant cost. |

---

## Project layout

```
yemaya/
  __main__.py        # entry point (yemaya.__main__:main)
  orchestrator.py    # CLI, commands (init/check/build-test/run), the run loop
  config.py          # global + project TOML loading (YEMAYA_HOME aware)
  builders.py        # build/test bridge to the stack adapters
  scratch.py         # isolated scratch (copies the referenced Make/ master + referenced siblings)
  rapport.py         # test-result + warning parsing (VERT/ROUGE or GREEN/RED)
  i18n.py            # UI language detection (fr if French OS, else en; YEMAYA_LANG override)
  commands.py        # external command discovery (yemaya.commands entry points)
  init_proj.py       # interactive onboarding wizard
  adapters/          # c-master, c-make, js-node, js-npm, python-stdlib (+ external via the `yemaya.adapters` entry-point group)
  (components: yemaya-agents provides the `run` command via entry points; the C/C++
   build master is the standalone Make/ repo — referenced via YEMAYA_MAKE_HOME / [make] home)
  vcs/               # svn, git (+ base)
```

## License

Copyright (c) Romain Légault. See repository for terms.
