# c-plain — C/C++ example (generic project)

A small C program (`calc`) built with **its own Makefile** — no Yemaya `Make/`
master, no `TARGET_DEPS`: the generic rule, `gcc` + `make` only.

## What it demonstrates
- A self-contained C project: its own `Makefile` and its own `test/Makefile`.
- The `c-make` adapter: each build step runs plain `make <target>` in its dir.
- The test binary is found at its own name (`test_calc`) in `test_bindir` — no
  master suffix convention (`<bits>`), no `debug/bin` layout.
- JSONL test output parsed by Yemaya.

## Structure
```
c-plain/
  calc/
    Makefile                 # calc target -> bin/calc (plain gcc)
    src/main.c               # implementation (add/sub/mul/div), UNIT_TEST guard
    test/Makefile            # test target -> test_calc (plain gcc)
    test/src/test_calc.c     # 5 cases, JSONL, includes src/main.c (UNIT_TEST)
```

> No `Make/` here and no master needed: this is the **generic** C/C++ story
> (`c-make`), in contrast to `c-calc` which uses the `c-master` adapter and the
> packaged `Make/` master (see `examples/README.md`). The shared Yemaya home is
> `../.yemaya/` (one home per workspace).

## Run
```sh
cd examples
YEMAYA_HOME=.yemaya yemaya check --project c-plain
YEMAYA_HOME=.yemaya yemaya build-test --project c-plain
```

## Expected output (build-test)
```
[yemaya] build [1/2] (c-plain/calc) $ make calc
[yemaya] build [1/2] (c-plain/calc) rc=0
[yemaya] build [2/2] (c-plain/calc/test) $ make test
[yemaya] build [2/2] (c-plain/calc/test) rc=0
[yemaya] test [1/1] test_calc (bindir=c-plain/calc/test)
[yemaya] test [1/1] test_calc rc=0
RESULT : GREEN
```
5 cases: `add`, `sub`, `mul`, `div`, `div_zero`.

> The result line is localized: `RESULTAT : VERT/ROUGE` on a French OS,
> `RESULT : GREEN/RED` otherwise (`YEMAYA_LANG=fr|en` to force).
