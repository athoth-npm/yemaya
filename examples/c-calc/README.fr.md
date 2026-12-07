# c-calc — exemple C/C++ (librairie partagee)

Une petite lib C (`libcalc`) avec un test d'integration qui lie contre elle, construite
via l'adaptateur `c-master` de Yemaya (contrat `Make/` + `TARGET_DEPS`).

## Ce que ca demontre
- Le maitre `Make/` + `setup` (le contrat de build).
- La delegation `$(MAKE_CMD)` avec `TARGET_DEPS` (les prereqs -> `-I` / `-L` / `-l`).
- Une lib partagee (`calc.so`) + un binaire de test qui y lie.
- La sortie de test JSONL parsee par Yemaya.

## Structure
```
c-calc/
  calc/
    Makefile                 # cible calc.so -> $(MAKE_CMD) calc.so "SRC=..." "MANIFEST=..."
    src/calc_ops.h           # API publique (utilise __PUBLIC__)
    src/calc_ops.c           # implementation (add/sub/mul/div)
    test/Makefile            # cible test -> prereqs ../debug/bin/calc.so + ../include/calc_ops.h
    test/src/test_calc.c     # 5 cas, JSONL, lie contre libcalc.so
```

> Pas de `Make/` ici : le maitre de build est la **source de verite du package**
> (un **repo standalone**, referencé via `YEMAYA_MAKE_HOME` / `[make] home` config). Yemaya le copie
> dans son scratch au moment du build — aucun double a maintenir. La home Yemaya
> partagee est `../.yemaya/`
> (une home par workspace — voir `examples/README.md`).

## Lancer
```sh
cd examples
YEMAYA_HOME=.yemaya YEMAYA_MAKE_HOME=<chemin-vers-Make> yemaya check --project c-calc
YEMAYA_HOME=.yemaya YEMAYA_MAKE_HOME=<chemin-vers-Make> yemaya build-test --project c-calc
```

> Astuce : après l'installateur en une fois du repo Make (`install.sh` /
> `install.bat`), `YEMAYA_MAKE_HOME` n'est plus nécessaire — `[make] home`
> dans la config fait le travail.

## Sortie attendue (build-test)
```
[yemaya] build [1/2] (c-calc/calc) $ make calc.so
[yemaya] build [1/2] (c-calc/calc) rc=0
[yemaya] build [2/2] (c-calc/calc/test) $ make test
[yemaya] build [2/2] (c-calc/calc/test) rc=0
[yemaya] test [1/1] test_calc (bindir=c-calc/calc/test/debug/bin)
[yemaya] test [1/1] test_calc rc=0
RESULTAT : VERT
```
5 cas : `add`, `sub`, `mul`, `div`, `div_zero`.

> La ligne de resultat est localisee : `RESULTAT : VERT/ROUGE` sur un OS francais,
> `RESULT : GREEN/RED` sinon (`YEMAYA_LANG=fr|en` pour forcer).
