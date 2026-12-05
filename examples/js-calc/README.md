# js-calc — pure JavaScript example

JS modules with a test using `node:assert` (no framework, no mandatory
`package.json`).

## What it demonstrates
- The `js-node` adapter (build = `node --check` per file, tests = `node <file>`).
- JSONL collection of the test output.

## Structure
```
js-calc/
  calc/
    calc.js                  # add/sub/mul/div (module.exports)
    test/calc.test.js        # 5 node:assert cases, JSONL
```

The shared Yemaya home is `../.yemaya/` (one home per workspace — see `examples/README.md`).

## Run
```sh
cd examples
YEMAYA_HOME=.yemaya yemaya check --project js-calc
YEMAYA_HOME=.yemaya yemaya build-test --project js-calc
```

## Expected output (build-test)
```
{"suite":"calc","case":"add","status":"pass",...}
{"suite":"calc","case":"sub","status":"pass",...}
{"suite":"calc","case":"mul","status":"pass",...}
{"suite":"calc","case":"div","status":"pass",...}
{"suite":"calc","case":"div_zero","status":"pass",...}
{"suite":"__run__","status":"pass","total":5,"passed":5,"failed":0}
RESULT : GREEN
```
