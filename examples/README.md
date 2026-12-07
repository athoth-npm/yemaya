# Yemaya — Examples

Five runnable examples — one per supported stack. They share a **single**
hermetic Yemaya home: `.yemaya/` right under `examples/` (config + one project
toml per example, **no secrets**). The only prerequisite is the stack's runtime.

| Example | Stack | Adapter | Runtime needed | Tests |
|---------|-------|---------|----------------|-------|
| [`c-calc`](c-calc/) | C (shared lib) | `c-master` | `make` + `gcc` (MSYS2/MinGW or Linux) | 5 (JSONL) |
| [`c-plain`](c-plain/) | C (generic) | `c-make` | `make` + `gcc` (MSYS2/MinGW or Linux) | 5 (JSONL) |
| [`py-calc`](py-calc/) | Python | `python-stdlib` | `python` (>= 3.10) | 5 (unittest) |
| [`js-calc`](js-calc/) | JavaScript (pure) | `js-node` | `node` (>= 18) | 5 (node:assert) |
| [`node-calc`](node-calc/) | Node.js | `js-npm` | `node` (>= 18) | 5 (node:test) |

## The shared home

`examples/` is itself a **workspace**; the single `.yemaya/` home sits right
under it — same rule as any real workspace: one home, several projects.

```
examples/
  .yemaya/
    config.toml              # workspace = "." (the examples dir), build_on = "local"
    projets/c-calc.toml      # path = "c-calc/calc"
    projets/c-plain.toml     # path = "c-plain/calc"
    projets/py-calc.toml     # path = "py-calc/calc"
    projets/js-calc.toml     # path = "js-calc/calc"
    projets/node-calc.toml   # path = "node-calc/calc"
  c-calc/  c-plain/  py-calc/  js-calc/  node-calc/
```

## Running an example

From the `examples/` directory, point `YEMAYA_HOME` at the shared home:

```sh
cd examples
YEMAYA_HOME=.yemaya YEMAYA_MAKE_HOME=<path-to-Make> yemaya check --project c-calc
YEMAYA_HOME=.yemaya YEMAYA_MAKE_HOME=<path-to-Make> yemaya build-test --project c-calc
```

> Tip: after the Make repo one-time installer (`install.sh` / `install.bat`),
> `YEMAYA_MAKE_HOME` is no longer needed — `[make] home` in config does the job.

On native Windows (cmd / PowerShell), set the variable first:

```powershell
$env:YEMAYA_HOME = ".yemaya"
yemaya build-test --project c-calc
```

The `run` command (the multi-agent LLM loop) is provided by the
`yemaya-agents` component (`pip install yemaya[agents]`) and needs a `[llm]` section in
`.yemaya/config.toml` — both are intentionally absent here (see the main README).

> The result line is localized: `RESULTAT : VERT/ROUGE` on a French OS,
> `RESULT : GREEN/RED` otherwise (`YEMAYA_LANG=fr|en` to force).

## Note on C/C++

Two C/C++ adapters, two stories:

- **`c-master`** (`c-calc`) — the **build master** (`Make/`: Makefile +
  `setup`), a **standalone repo** you clone where you want. yemaya references it
  (never embeds it) — resolution order: `YEMAYA_MAKE_HOME`, then `[make] home` in
  config (set once by the Make repo install scripts), then `MAKE_CMD`; the project
  Makefile delegates to `$(MAKE_CMD)` with `TARGET_DEPS`, and
  the scratch copies the master at build time. Nothing to copy into the examples.
- **`c-make`** (`c-plain`) — the **generic** C/C++ project: its own `Makefile`,
  `gcc` + `make` only. Each build step runs plain `make <target>` in its dir.

## No secrets

No example contains an API key, an internal IP, or a local project name. The
`[llm]` section is intentionally absent: `check` will report the LLM as to-be-
verified until you add your own `[llm]` config.
