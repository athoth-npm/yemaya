# Yemaya — Examples (FR)

Cinq exemples executables — un par stack prise en charge. Ils partagent une
**unique** home Yemaya hermetique : `.yemaya/` juste sous `examples/` (config +
un toml projet par exemple, **aucun secret**). La seule prerequis est le runtime
de la stack.

| Exemple | Stack | Adaptateur | Runtime requis | Tests |
|---------|-------|-----------|----------------|-------|
| [`c-calc`](c-calc/) | C (lib. partagee) | `c-master` | `make` + `gcc` (MSYS2/MinGW ou Linux) | 5 (JSONL) |
| [`c-plain`](c-plain/) | C (generique) | `c-make` | `make` + `gcc` (MSYS2/MinGW ou Linux) | 5 (JSONL) |
| [`py-calc`](py-calc/) | Python | `python-stdlib` | `python` (>= 3.10) | 5 (unittest) |
| [`js-calc`](js-calc/) | JavaScript (pur) | `js-node` | `node` (>= 18) | 5 (node:assert) |
| [`node-calc`](node-calc/) | Node.js | `js-npm` | `node` (>= 18) | 5 (node:test) |

## La home partagee

`examples/` est lui-meme un **workspace** ; la home `.yemaya/` unique vit juste
dessous — meme regle qu'un workspace reel : une home, plusieurs projets.

```
examples/
  .yemaya/
    config.toml              # workspace = "." (le repertoire examples/), build_on = "local"
    projets/c-calc.toml      # path = "c-calc/calc"
    projets/c-plain.toml     # path = "c-plain/calc"
    projets/py-calc.toml     # path = "py-calc/calc"
    projets/js-calc.toml     # path = "js-calc/calc"
    projets/node-calc.toml   # path = "node-calc/calc"
  c-calc/  c-plain/  py-calc/  js-calc/  node-calc/
```

## Lancer un exemple

Depuis le repertoire `examples/`, pointe `YEMAYA_HOME` vers la home partagee :

```sh
cd examples
YEMAYA_HOME=.yemaya yemaya check --project c-calc       # valide l'env + l'adaptateur
YEMAYA_HOME=.yemaya yemaya build-test --project c-calc  # build + tests (attendu : VERT)
```

Sous Windows natif (cmd / PowerShell), defini la variable d'abord :

```powershell
$env:YEMAYA_HOME = ".yemaya"
yemaya build-test --project c-calc
```

La commande `run` (boucle multi-agents avec LLM) exige une section `[llm]` dans
`.yemaya/config.toml` — absente ici par defaut (voir le README principal).

> La ligne de resultat est localisee : `RESULTAT : VERT/ROUGE` sur un OS
> francais, `RESULT : GREEN/RED` sinon (`YEMAYA_LANG=fr|en` pour forcer).

## Note C/C++

Deux adaptateurs C/C++, deux histoires :

- **`c-master`** (`c-calc`) — le **maitre de build** Yemaya (`Make/` : Makefile
  + `setup`), dont la **source de verite est le paquet `yemaya-make`** (dependance pip
  installee avec yemaya). Le Makefile projet delegue a `$(MAKE_CMD)` avec
  `TARGET_DEPS` ; yemaya recupere le maitre au moment du build (scratch). Rien a
  copier dans les exemples.
- **`c-make`** (`c-plain`) — le projet C/C++ **generique** : son propre
  `Makefile`, `gcc` + `make` seulement. Chaque etape lance un `make <cible>`
  simple dans son repertoire.

## Aucun secret

Aucun exemple ne contient de cle API, d'IP interne ou de nom de projet local. La
section `[llm]` est volontairement absente : `check` rapportera le LLM comme a
verifier tant que tu n'ajoutes pas ta propre config `[llm]`.
