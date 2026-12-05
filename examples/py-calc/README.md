# py-calc — Python example

A small Python library (`calc`) with `unittest` tests (stdlib, **no pytest**).

## What it demonstrates
- The `python-stdlib` adapter (build = `compileall`, tests = `unittest` via `test_cmd`).
- The `{python}` placeholder in `test_cmd` (substituted by the real executable:
  portable Windows/Linux, avoids the Microsoft Store `python` stub).

## Structure
```
py-calc/
  calc/
    calc.py                  # add/sub/mul/div
    tests/test_calc.py       # 5 unittest tests
```

The shared Yemaya home is `../.yemaya/` (one home per workspace — see `examples/README.md`).

## Run
```sh
cd examples
YEMAYA_HOME=.yemaya yemaya check --project py-calc
YEMAYA_HOME=.yemaya yemaya build-test --project py-calc
```

## Expected output (build-test)
```
python syntax check ok
test_add ... ok
test_sub ... ok
test_mul ... ok
test_div ... ok
test_div_zero ... ok
Ran 5 tests in 0.001s
OK
RESULT : GREEN
```
