# c-calc — exemple C/C++ (librairie partagee)

Une petite lib C (`libcalc`) avec un test d'integration qui lie contre elle, construite
via le contrat `Make/` + `TARGET_DEPS` de Yemaya.

## Ce que ca demontre
- Le maitre `Make/` + `setup` (le contrat de build).
- La delegation `$(MAKE_CMD)` avec `TARGET_DEPS` (les prereqs -> `-I` / `-L` / `-l`).
- Une lib partagee (`calc.so`) + un binaire de test qui y lie.
- La sortie de test JSONL parsee par Yemaya.

## Structure
```
c-calc/
  .yemaya/config.toml        # workspace = "." , build_on = "local" (pas de [llm])
  .yemaya/projets/calc.toml  # config du projet (adapter c-make, steps, test_binaries)
  calc/
    Makefile                 # cible calc.so -> $(MAKE_CMD) calc.so "SRC=..." "MANIFEST=..."
    src/calc_ops.h           # API publique (utilise __PUBLIC__)
    src/calc_ops.c           # implementation (add/sub/mul/div)
    test/Makefile            # cible test -> prereqs ../debug/bin/calc.so + ../include/calc_ops.h
    test/src/test_calc.c     # 5 cas, JSONL, lie contre libcalc.so
```

> Pas de `Make/` ici : le maitre de build est la **source de verite du package**
> (`yemaya/templates/Make/` dans le wheel). Yemaya le recupere au moment du build
> (scratch) quand le workspace n'en porte pas — aucun double a maintenir.

## Lancer
```sh
cd examples/c-calc
YEMAYA_HOME=.yemaya yemaya check --project calc
YEMAYA_HOME=.yemaya yemaya build-test --project calc
```

## Sortie attendue (build-test)
```
[yemaya] build [1/2] (calc) $ make calc.so
[yemaya] build [1/2] (calc) rc=0
[yemaya] build [2/2] (calc/test) $ make test
[yemaya] build [2/2] (calc/test) rc=0
[yemaya] test [1/1] test_calc (bindir=calc/test/debug/bin)
[yemaya] test [1/1] test_calc rc=0
RESULTAT : VERT
```
5 cas : `add`, `sub`, `mul`, `div`, `div_zero`.
