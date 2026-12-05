# node-calc — Node.js example

A Node.js project (`package.json`) with tests via the **built-in** `node --test`
runner (Node >= 18) — **no `npm install`**, so offline.

## What it demonstrates
- The `js-npm` adapter (build via `package.json` / `test_cmd`, no third-party dep).
- The native `node:test` runner (Node >= 18), no external framework.

## Structure
```
node-calc/
  calc/
    package.json             # name/version/scripts.test = "node --test"
    calc.js                  # add/sub/mul/div (module.exports)
    test/calc.test.js        # 5 node:test tests
```

The shared Yemaya home is `../.yemaya/` (one home per workspace — see `examples/README.md`).

## Run
```sh
cd examples
YEMAYA_HOME=.yemaya yemaya check --project node-calc
YEMAYA_HOME=.yemaya yemaya build-test --project node-calc
```

## Expected output (build-test)
```
tests 5
pass 5
fail 0
RESULT : GREEN
```
