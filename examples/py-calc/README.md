# py-calc — exemple Python

Une petite lib Python (`calc`) avec des tests `unittest` (stdlib, **pas de pytest**).

## Ce que ca demontre
- L'adaptateur `python-stdlib` (build = `compileall`, tests = `unittest` via `test_cmd`).
- Le placeholder `{python}` dans `test_cmd` (substitue par l'executable reel : portable
  Windows/Linux, evite le stub `python` du Microsoft Store).

## Structure
```
py-calc/
  .yemaya/config.toml        # workspace = "." , build_on = "local"
  .yemaya/projets/calc.toml  # adapter python-stdlib, test_cmd = "{python} -m unittest discover -s tests -v"
  calc/
    calc.py                  # add/sub/mul/div
    tests/test_calc.py       # 5 tests unittest
```

## Lancer
```sh
cd examples/py-calc
YEMAYA_HOME=.yemaya yemaya check --project calc
YEMAYA_HOME=.yemaya yemaya build-test --project calc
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
