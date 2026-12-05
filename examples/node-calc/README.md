# node-calc — exemple Node.js

Un projet Node.js (`package.json`) avec des tests via le testeur **built-in**
`node --test` (Node >= 18) — **aucun `npm install`**, donc offline.

## Ce que ca demontre
- L'adaptateur `node-npm` (build via `package.json` / `test_cmd`, pas de dep tierce).
- Le testeur natif `node:test` (Node >= 18), sans framework externe.

## Structure
```
node-calc/
  .yemaya/config.toml        # workspace = "." , build_on = "local"
  .yemaya/projets/calc.toml  # adapter node-npm, test_cmd = "node --test"
  calc/
    package.json             # name/version/scripts.test = "node --test"
    calc.js                  # add/sub/mul/div (module.exports)
    test/calc.test.js        # 5 tests node:test
```

## Lancer
```sh
cd examples/node-calc
YEMAYA_HOME=.yemaya yemaya check --project calc
YEMAYA_HOME=.yemaya yemaya build-test --project calc
```

## Sortie attendue (build-test)
```
tests 5
pass 5
fail 0
RESULTAT : VERT
```
