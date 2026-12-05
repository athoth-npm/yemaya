# c-plain — exemple C/C++ (projet generique)

Un petit programme C (`calc`) construit avec **son propre Makefile** — pas de
maitre `Make/` Yemaya, pas de `TARGET_DEPS` : la regle generique, `gcc` +
`make` seulement.

## Ce que ca demontre
- Un projet C autonome : son propre `Makefile` et son propre `test/Makefile`.
- L'adaptateur `c-make` : chaque etape de build lance un `make <cible>` simple
  dans son repertoire.
- Le binaire de test est trouve a son propre nom (`test_calc`) dans
  `test_bindir` — pas de convention de suffixe du maitre (`<bits>`), pas de
  layout `debug/bin`.
- La sortie de test JSONL parsee par Yemaya.

## Structure
```
c-plain/
  calc/
    Makefile                 # cible calc -> bin/calc (gcc simple)
    src/main.c               # implementation (add/sub/mul/div), garde UNIT_TEST
    test/Makefile            # cible test -> test_calc (gcc simple)
    test/src/test_calc.c     # 5 cas, JSONL, inclut src/main.c (UNIT_TEST)
```

> Pas de `Make/` ici et pas de maitre necessaire : c'est l'histoire C/C++
> **generique** (`c-make`), par contraste avec `c-calc` qui utilise
> l'adaptateur `c-master` et le maitre `Make/` du package (voir
> `examples/README.md`). La home Yemaya partagee est `../.yemaya/` (une home
> par workspace).

## Lancer
```sh
cd examples
YEMAYA_HOME=.yemaya yemaya check --project c-plain
YEMAYA_HOME=.yemaya yemaya build-test --project c-plain
```

## Sortie attendue (build-test)
```
[yemaya] build [1/2] (c-plain/calc) $ make calc
[yemaya] build [1/2] (c-plain/calc) rc=0
[yemaya] build [2/2] (c-plain/calc/test) $ make test
[yemaya] build [2/2] (c-plain/calc/test) rc=0
[yemaya] test [1/1] test_calc (bindir=c-plain/calc/test)
[yemaya] test [1/1] test_calc rc=0
RESULTAT : VERT
```
5 cas : `add`, `sub`, `mul`, `div`, `div_zero`.

> La ligne de resultat est localisee : `RESULTAT : VERT/ROUGE` sur un OS
> francais, `RESULT : GREEN/RED` sinon (`YEMAYA_LANG=fr|en` pour forcer).
