# js-calc — exemple JavaScript pur

Des modules JS avec un test utilisant `node:assert` (pas de framework, pas de
`package.json` obligatoire).

## Ce que ca demontre
- L'adaptateur `js-node` (build = `node --check` sur chaque fichier, tests = `node <file>`).
- La collecte JSONL de la sortie du test.

## Structure
```
js-calc/
  .yemaya/config.toml        # workspace = "." , build_on = "local"
  .yemaya/projets/calc.toml  # adapter js-node, suites = ["test/calc.test.js"]
  calc/
    calc.js                  # add/sub/mul/div (module.exports)
    test/calc.test.js        # 5 cas node:assert, JSONL
```

## Lancer
```sh
cd examples/js-calc
YEMAYA_HOME=.yemaya yemaya check --project calc
YEMAYA_HOME=.yemaya yemaya build-test --project calc
```

## Sortie attendue (build-test)
```
{"suite":"calc","case":"add","status":"pass",...}
{"suite":"calc","case":"sub","status":"pass",...}
{"suite":"calc","case":"mul","status":"pass",...}
{"suite":"calc","case":"div","status":"pass",...}
{"suite":"calc","case":"div_zero","status":"pass",...}
{"suite":"__run__","status":"pass","total":5,"passed":5,"failed":0}
RESULTAT : VERT
```
