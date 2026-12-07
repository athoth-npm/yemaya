# c-calc — C/C++ example (shared library)

A small C library (`libcalc`) with an integration test that links against it,
built through Yemaya's `c-master` adapter (`Make/` + `TARGET_DEPS` contract).

## What it demonstrates
- The `Make/` master + `setup` (the build contract).
- `$(MAKE_CMD)` delegation with `TARGET_DEPS` (prereqs → `-I` / `-L` / `-l`).
- A shared library (`calc.so`) + a test binary that links against it.
- JSONL test output parsed by Yemaya.

## Structure
```
c-calc/
  calc/
    Makefile                 # calc.so target -> $(MAKE_CMD) calc.so "SRC=..." "MANIFEST=..."
    src/calc_ops.h           # public API (uses __PUBLIC__)
    src/calc_ops.c           # implementation (add/sub/mul/div)
    test/Makefile            # test target -> prereqs ../debug/bin/calc.so + ../include/calc_ops.h
    test/src/test_calc.c     # 5 cases, JSONL, links against libcalc.so
```

> No `Make/` here: the build master is the **package's source of truth**
> (a **standalone repo**, referenced via `YEMAYA_MAKE_HOME` / `[make] home` config). Yemaya copies it
> into its scratch at build time — nothing to duplicate. The shared Yemaya home is
> `../.yemaya/`
> (one home per workspace — see `examples/README.md`).

## Run
```sh
cd examples
YEMAYA_HOME=.yemaya YEMAYA_MAKE_HOME=<path-to-Make> yemaya check --project c-calc
YEMAYA_HOME=.yemaya YEMAYA_MAKE_HOME=<path-to-Make> yemaya build-test --project c-calc
```

> Tip: after the Make repo one-time installer (`install.sh` / `install.bat`),
> `YEMAYA_MAKE_HOME` is no longer needed — `[make] home` in config does the job.

## Expected output (build-test)
```
[yemaya] build [1/2] (c-calc/calc) $ make calc.so
[yemaya] build [1/2] (c-calc/calc) rc=0
[yemaya] build [2/2] (c-calc/calc/test) $ make test
[yemaya] build [2/2] (c-calc/calc/test) rc=0
[yemaya] test [1/1] test_calc (bindir=c-calc/calc/test/debug/bin)
[yemaya] test [1/1] test_calc rc=0
RESULT : GREEN
```
5 cases: `add`, `sub`, `mul`, `div`, `div_zero`.

> The result line is localized: `RESULTAT : VERT/ROUGE` on a French OS,
> `RESULT : GREEN/RED` otherwise (`YEMAYA_LANG=fr|en` to force).
