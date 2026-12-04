# yemaya

> **yemaya** — a goal-oriented, multi-agent pipeline that builds a project in an
> isolated scratch space, runs its test suites, and (when you allow it) has an LLM
> review the code, fix defects, and re-test — until a goal is reached.

Agnostic by design: it works across build **adapters** (C/C++ + `Make/`, and
adapters for JS / Node / Python) and **VCS** backends (SVN, Git).

**Start here:** the [`examples/`](examples/) directory ships four self-contained,
runnable projects — one per stack. Every feature below is demonstrated by running one
of them.

---

## Quickstart (the `c-calc` example, end to end)

Clone the repo, then run the C/C++ example from its own folder:

```bash
git clone https://github.com/<you>/yemaya.git
cd yemaya/examples/c-calc

# validate the environment + adapter (no LLM needed)
YEMAYA_HOME=.yemaya yemaya check --project calc

# build + run the tests — expect: RESULTAT : VERT
YEMAYA_HOME=.yemaya yemaya build-test --project calc
```

Expected output:

```
workspace : . OK
projet    : calc OK
AGENTS.md : OK
passerelle: c_make — OK
...
[yemaya] build [1/2] (calc) $ make calc.so
[yemaya] build [1/2] (calc) rc=0
[yemaya] build [2/2] (calc/test) $ make test
[yemaya] build [2/2] (calc/test) rc=0
[yemaya] test [1/1] test_calc (bindir=calc/test/debug/bin)
[yemaya] test [1/1] test_calc rc=0
RESULTAT : VERT
```

On native Windows (cmd / PowerShell), set the variable first:

```powershell
$env:YEMAYA_HOME = ".yemaya"
yemaya build-test --project calc
```

Each example is **hermetic**: it carries its own `.yemaya/` config (workspace +
project, **no secrets**), so the only prerequisite is the stack's runtime. See
[`examples/README.md`](examples/README.md) for the full table and per-stack notes.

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
(See [The run loop](#the-run-loop) for the full, detailed diagram.)

**See it on `c-calc`:** plant a bug (make `calc_add` return `a - b`), then run the
cycle with `--dry-run --auto-approve`. The LLM review reports
`REV-001 src/calc_ops.c:4 — calc_add uses subtraction instead of addition`, the patch
fixes it, the re-test goes VERT, and the run stops (convergence). The workspace is
untouched (`--dry-run` makes no commit).

---

## How it all fits together

Three things stay independent — keeping them separate is what makes yemaya portable:

1. **yemaya** — the tool. A Python package, distributed via **GitHub / pip**.
2. **Your workspace** — a directory that holds the `Make/` build master and one or
   more projects.
3. **The project VCS** — each project is its own working copy (its own **SVN** repo
   internally, Git, or none).

### The workspace layout

```
~/.yemaya/                        # Yemaya home (config only — no source)
  config.toml                     #   workspace + build_on + [llm]
  projets/<name>.toml             #   per-project config (adapter, vcs, steps…)
  cycles/<name>.json              #   run journals (appended by `run`)

<workspace>/                      # e.g. /home/user/share/Projects/work
  Make/                           # build master (Makefile, setup, setup.bat, include/)
  Common/                         # global headers (if any)
  ProjA/                          # a project = a VCS working copy (its own SVN repo)
  ProjB/
```

### Where the `Make/` master comes from

One master, **one source of truth**: `yemaya/templates/Make/` inside the package.
Nothing is ever duplicated by hand:

```mermaid
flowchart TD
    T["yemaya/templates/Make/ — in the wheel (packaged source of truth)"]
    W["workspace/Make/ — internal workspaces: its own SVN repo"]
    S["scratch/Make/ — throwaway build copy"]
    T -- "yemaya init: installs it if missing" --> W
    W -- "scratch copies the workspace master" --> S
    T -- "fallback when the workspace has no Make/" --> S
```

- **External user** (pip / clone): the workspace usually has no `Make/`. `yemaya
  init` installs it from the template; any build recovers it from the template into
  the scratch when it is missing. `pip install` alone is enough for C/C++.
- **Internal workspace**: the workspace's own `Make/` (its SVN repo) **is** the
  source of truth — the scratch copies from there; the packaged template is only a
  fallback.

> **Sync note (internal):** the packaged `yemaya/templates/Make/` is a snapshot of
> the SVN `Make` master. When the SVN contract evolves, refresh the template so
> external users get the same master.

### GitHub (the tool) vs SVN (the projects)

```mermaid
flowchart LR
    GH["GitHub / PyPI — the yemaya tool"]
    subgraph SVN["Internal infrastructure (SVN)"]
        RM["Make repo — the master"]
        R1["ProjA repo"]
        R2["ProjB repo"]
    end
    GH -- "pip install / git clone" --> M["your machine"]
    RM -- "svn checkout" --> M
    R1 -- "svn checkout" --> M
    R2 -- "svn checkout" --> M
    M -- "run: patch + svn commit, per project" --> R1
```

- **GitHub / PyPI** hosts the **tool** (this repo). Versioned in git, installed with
  `pip`.
- **SVN** hosts the **projects** (and the `Make/` master internally). Each project is
  its own repo/working copy; the project toml sets `vcs = "svn"`, and every approved
  patch is `svn commit`-ed **in the project directory** — i.e. into that project's
  repo.
- The two never mix: yemaya never pushes to GitHub on your behalf, and project
  history stays in SVN.

---

## Highlights

- **Zero third-party Python dependencies.** Pure standard library. Requires
  **Python ≥ 3.10** (for `tomllib`).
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
# or, straight from a git remote:
pip install "git+https://github.com/<you>/yemaya.git"
```

### From a local checkout (editable)

```bash
git clone https://github.com/<you>/yemaya.git
cd yemaya
pip install -e .
```

You then have a `yemaya` command on your `PATH`. The `Make/` build master lives in
**one place: `yemaya/templates/Make/` inside the package** (the single source of
truth) — `pip install` alone is enough for C/C++. Builds pick the master up from
that template whenever the workspace has no `Make/` (the examples rely on this);
`yemaya init` can also install it into a new workspace.

> **No pip?** You can also run it in place:
> `PYTHONPATH=/path/to/yemaya python3 -m yemaya <command> --project <name>`

### System dependencies (per stack)

| Stack | Runtime needed |
|---|---|
| C/C++ (`c_make`) | `make` (GNU) + `gcc` + `bash` + `gawk` + `md5sum` — MSYS2 on Windows |
| Python (`python`) | `python` ≥ 3.10 |
| JavaScript (`js_pure`) | `node` ≥ 18 |
| Node.js (`nodejs`) | `node` ≥ 18 |
| VCS | `svn` and/or `git` |
| LLM (`run` / `check`) | an OpenAI-compatible endpoint |

Install **MSYS2** on Windows and `pacman -S make mingw-w64-x86_64-gcc` (plus the
coreutils) to get the windows/POSIX toolchain. yemaya auto-detects the MSYS2 root
(`C:\msys64`, `C:\msys32`, …) and uses a **coherent** bash+make pair from it.

---

## Configuration

Two TOML files, under the **Yemaya home** directory (default `~/.yemaya`,
override with the `YEMAYA_HOME` environment variable). The examples set
`YEMAYA_HOME=.yemaya` so each is self-contained.

### Global — `config.toml`

```toml
workspace = "/home/user/share/Projects/work"   # root that contains the projects
build_on  = "local"        # "local" = build on the machine running yemaya
                           # "linux" = legacy: tar the scratch over SSH to [remote].host

[llm]
base_url = "http://192.0.2.10:8000/v1"         # your OpenAI-compatible endpoint
key      = "sk-your-api-key"
model    = ""               # empty = auto-discovered via /v1/models
timeout  = 1800             # large models are slow on big fix prompts

[remote]                    # ignored when build_on = "local"
host    = "build-host.example"
scratch = "/tmp/yemaya_scratch"

[scratch]
root = ""                   # empty = system temp (a LOCAL disk). Override to relocate.
```

> **Windows note.** `~/.yemaya` resolves to `%USERPROFILE%\.yemaya`. Set
> `YEMAYA_HOME` to relocate it. Keep the **scratch** on a **local** disk: PE
> executables and `gcc` object files often cannot be created/run on a *network/mounted*
> drive (e.g. `U:\`), while they work fine from a local path. The default (system temp)
> is always local.

### Project — `projets/<name>.toml`

From `examples/c-calc/.yemaya/projets/calc.toml`:

```toml
name   = "calc"
path   = "calc"              # directory under the workspace
adapter = "c_make"
vcs    = "none"              # "svn" | "git" | "none"
shared = true

[build]
mode          = "debug"      # "nodebug" | "debug"
bits          = 64           # 32 | 64
steps         = [ ["calc","calc.so"], ["calc/test","test"] ]
test_bindir   = "calc/test/debug/bin"
test_binaries = [ "test_calc" ]

[test]
suites = [ "test/src/test_calc.c" ]

[agents]
max_retries    = 2
```

> **`steps` is the field to align with the project's real Makefile.** Each entry is
> `[dir, make-target]` (dir relative to the workspace root). For `calc` the library
> builds first (`calc.so`), then the test module (`calc/test` → `test`).

---

## The build contract (`Make/` + `TARGET_DEPS` + `MAKE_CMD`)

The C/C++ adapter drives a **frozen master Makefile** (`Make/Makefile`) plus a
`Make/setup` (POSIX) / `Make/setup.bat` (Windows) script. The master's **single
source of truth is `yemaya/templates/Make/` in the package**: when the workspace has
no `Make/`, builds recover it from the template (the examples work that way); `yemaya
init` can also install it into a new workspace.

### How `MAKE_CMD` works

```mermaid
flowchart TD
    A["Make/setup <mode> — sourced in a FRESH shell per build step"]
    B["export MAKE_CMD = make -f <Make>/Makefile 'TARGET_DEPS=$^'"]
    C["project Makefile — calc.so:  $(MAKE_CMD) calc.so 'SRC=calc_ops.c'"]
    D["sub-make re-reads the MASTER with TARGET_DEPS = the rule's prerequisites"]
    E["master: include/*.h deps → -I<dir>"]
    F["master: …/bin/*.so deps → -L<dir> + -l<name><bits>"]
    G["master: generates include/<hdr> (public header, __OWNER__)"]
    H["master: emits bin/<name><bits>, bin/lib<name><bits>.so"]
    A --> B --> C --> D
    D --> E
    D --> F
    D --> G
    D --> H
```

Key points:

- `$^` is **not** a bash parameter — bash leaves it literal, so **make** expands it
  as the automatic "prerequisites" variable inside each recipe.
- The variable is a **session** export, so each build step runs in its own shell
  (`source Make/setup <mode> && … && make <target>`). That is why the project toml
  lists `steps` as a sequence: `[["calc","calc.so"], ["calc/test","test"]]`.
- The name is **`MAKE_CMD`** (not `MAKE`) on purpose: self-documenting, and it does
  **not** clobber make's built-in `$(MAKE)` variable (which the master still uses for
  its own sub-directory recursion).

On the `c-calc` files:

1. `c-calc/calc/Makefile` delegates to the master:
   ```make
   calc.so:
   	$(MAKE_CMD) calc.so "SRC=calc_ops.c" "MANIFEST=calc_ops.h"
   ```
   and `c-calc/calc/test/Makefile`:
   ```make
   test: ../debug/bin/calc.so ../include/calc_ops.h
   	$(MAKE_CMD) test_calc "SRC=test_calc.c"
   ```
2. The master turns `TARGET_DEPS` into compiler/linker flags:
   - `include/*.h` deps → `-I…` (and copies external headers `…/src/*.h` → `…/include/*.h`)
   - `…/bin/*.so` deps → `-L…` + `-l<name><bits>` (so the test links `libcalc64.so`)
   - generates a public header in `include/` with a computed `__OWNER__` (MD5)
   - emits artifacts `bin/<name><bits>` and `bin/lib<name><bits>.so`

> **windows/POSIX:** the `.so` files gcc produces are PE DLLs, and MinGW's `ld`
> resolves `-l<name>` only against an import library. The master therefore emits a
> companion `lib<name><bits>.a` next to each `.so` (gated on `MAKE_PE_LIBS`, a no-op
> on native Linux).

---

## Adopting an existing project

yemaya **adopts** an existing project — it never rewrites it:

```
1  yemaya init --workspace <ws> --project <name> --adapter c_make --vcs svn
      → mode "adoption": existing sources and Makefiles are KEPT
      → writes ~/.yemaya/projets/<name>.toml
      → appends a technical section to <name>/AGENTS.md
2  align `steps` in the toml with the real Makefile targets
      (init warns when the Makefile pre-existed; each entry is [dir, make-target])
3  yemaya check --project <name>        → env, adapter, VCS, LLM
4  yemaya build-test --project <name>   → VERT/ROUGE baseline (no LLM)
5  yemaya run --project <name>          → the goal-oriented cycle
```

The project's `AGENTS.md` is read by the LLM agents (review + fix) — write the
objective, the protected files, and the constraints there.

---

## Commands

Run `yemaya --help` for the full option list.

| Command | LLM? | Purpose |
|---|---|---|
| `init` | no | Onboard a **new** project (or **adopt** an existing one): writes `projets/<name>.toml`, installs `Make/` (C/C++, if missing), and a technical section in the project's `AGENTS.md`. |
| `check --project X` | probe only | Validate the environment: workspace, project dir, `AGENTS.md`, adapter, VCS, LLM (served model), SSH. Diagnostic — no build. |
| `build-test --project X` | **no** | Build in a fresh scratch + run the test suites. Prints the log, a JSON `{results, summary, failures}` and `RESULTAT : VERT/ROUGE`. Exit code `0`/`1`. |
| `run --project X` | **yes** | The full goal-oriented cycle (baseline → review → fix → gate → re-test → commit). |

### Running the examples

```bash
cd examples/c-calc
YEMAYA_HOME=.yemaya yemaya check --project calc        # diagnose
YEMAYA_HOME=.yemaya yemaya build-test --project calc   # build + test (VERT)

# full LLM cycle (needs [llm] in .yemaya/config.toml): no commit, auto-approve
YEMAYA_HOME=.yemaya yemaya run --project calc --max-it 3 --dry-run --auto-approve
```

`run` options: `--max-it` (iterations), `--goal-type {zero_critical_bugs,
feature_verified}`, `--feature` (required for `feature_verified`), `--severity`
(repeatable, default `critical`), `--file` (repeatable, restricts the analysis
scope), `--dry-run` / `--no-dry-run` (VCS commit), `--auto-approve` (skip the gate),
`--non-interactive` (no wizard).

---

## The run loop

Each iteration, step by step:

```mermaid
flowchart TD
    A["1 · baseline — fresh scratch: build + test → VERT/ROUGE, failures, warnings"]
    B["2 · review (LLM) — sources + failures + warnings + goal + AGENTS.md → findings"]
    C{"3 · goal met?"}
    D["4 · fix (LLM) — unified patch for the first blocking finding"]
    E{"5 · gate — 'apply + commit? [o/N]' (human, or --auto-approve)"}
    F["6 · trial — patch in a TRIAL scratch → re-test"]
    G{"VERT?"}
    H["feedback to the LLM → retry (max_retries)"]
    I["7 · commit — patch + svn commit in the working copy (skipped with --dry-run)"]
    J["8 · journal (cycles/<name>.json) → next iteration"]
    Z["STOP — journal entry"]
    A --> B --> C
    C -- yes --> Z
    C -- no --> D --> E
    E -- rejected --> Z
    E -- approved --> F --> G
    G -- no --> H --> D
    G -- yes --> I --> J
    J -. "until max-it" .-> A
```

Notes:

- Builds are **isolated**: the baseline and the trial each use a throwaway scratch
  (project + `Make/` master copied in). The workspace is only modified by a
  validated patch.
- `--dry-run` skips step 7 entirely (no VCS commit) — the safest way to explore.
- **Stop reasons:** goal met · no actionable finding · convergence (a handled
  finding reappears) · `max-it` reached.

---

## Stacks

| Stack | Example | Build | Test |
|---|---|---|---|
| C/C++ | [`c-calc`](examples/c-calc/) | `Make/` master + `TARGET_DEPS` | JSONL from the test binary |
| Python | [`py-calc`](examples/py-calc/) | `compileall` (syntax) | `unittest` (stdlib, via `test_cmd`) |
| JavaScript | [`js-calc`](examples/js-calc/) | `node --check` per file | `node <file>` (`node:assert`), JSONL |
| Node.js | [`node-calc`](examples/node-calc/) | `package.json` / `test_cmd` | `node --test` (built-in, Node ≥ 18, offline) |

The Python adapter supports a `{python}` placeholder in `build_cmd`/`test_cmd`,
substituted with the real interpreter — so a TOML like
`test_cmd = "{python} -m unittest discover -s tests -v"` is portable across
Windows (`py`) and Linux (`python3`).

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
| `$(MAKE_CMD)` empty in a recipe / `X: command not found` | Crossed MSYS runtime (e.g. Git Bash driving an MSYS2 `make`). yemaya auto-selects a coherent MSYS2 bash; if you drive it manually, use the same runtime for bash and make. |
| `Cannot create temporary file in C:\WINDOWS\` (MSYS2 gcc) | Set `TMPDIR`/`TMP`/`TEMP` to a writable local dir (e.g. `/tmp`). |
| `ld: cannot find -l<name>` (MSYS2) | The companion `.a` is missing — ensure the master's `PE_LIB_COPY` ran (MinGW detected via `gcc -dumpmachine`). |
| `gcc` → "can't create … .o: Invalid argument" | The scratch is on a network/mounted drive. Keep `[scratch] root` on a **local** disk (default = system temp). |
| Test binary `Permission denied` on a mounted/network drive | PE executables can't run from a network share. Keep the scratch root on a **local** disk. |
| `llm : NON CONFIGURE` in `check` | No `[llm]` section. Add one (see Configuration). `build-test` does not need the LLM. |
| `llm : ECHOUE` in `check` | Wrong `base_url`/`key`, or the endpoint is down. |
| `python` not found (Python adapter) | Use the `{python}` placeholder in `test_cmd`/`build_cmd` (substituted with the real interpreter). |
| `run` LLM call times out | The model is slow for large code-fix prompts. Raise `[llm] timeout`. |

---

## Project layout

```
yemaya/
  __main__.py        # entry point (yemaya.__main__:main)
  orchestrator.py    # CLI, commands (init/check/build-test/run), the run loop
  config.py          # global + project TOML loading (YEMAYA_HOME aware)
  builders.py        # build/test bridge to the stack adapters
  scratch.py         # isolated scratch (project + Make/ master + referenced siblings)
  rapport.py         # test-result + warning parsing, VERT/ROUGE
  gates.py           # patch gates (human/auto)
  patch.py           # patch application
  llm.py             # lightweight OpenAI/Ollama-compatible HTTP client (urllib)
  init_proj.py       # onboarding (CLI + wizard)
  adapters/          # c_make, js_pure, nodejs, python_proj (+ base)
  agents/            # review, coder, tester (LLM agents)
  vcs/               # svn, git, none (+ base)
  templates/Make/    # the C/C++ build master — packaged source of truth
examples/
  c-calc/ py-calc/ js-calc/ node-calc/   # self-contained, runnable examples
doc/                 # HTML documentation (en + fr)
```

## License

Copyright (c) Romain Légault. See repository for terms.
