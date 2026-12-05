# py-calc — exemple Python

Une petite lib Python (`calc`) avec des tests `unittest` (stdlib, **pas de pytest**).

## Ce que ca demontre
- L'adaptateur `python-stdlib` (build = `compileall`, tests = `unittest` via `test_cmd`).
- Le placeholder `{python}` dans `test_cmd` (substitue par l'executable reel : portable
  Windows/Linux, evite le stub `python` du Microsoft Store).

## Structure
```
py-calc/
  calc/
    calc.py                  # add/sub/mul/div
    tests/test_calc.py       # 5 tests unittest
```

La home Yemaya partagee est `../.yemaya/` (une home par workspace — voir `examples/README.md`).

## Lancer
```sh
cd examples
YEMAYA_HOME=.yemaya yemaya check --project py-calc
YEMAYA_HOME=.yemaya yemaya build-test --project py-calc
```

## Sortie attendue (build-test)
```
python syntax check ok
test_add ... ok
test_sub ... ok
test_mul ... ok
test_div ... ok
test_div_zero ... ok
Ran 5 tests in 0.001s
OK
RESULTAT : VERT
```
