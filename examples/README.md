# Yemaya — Examples

Quatre exemples autonomes et executables — un par stack prise en charge. Chaque
exemple est **hermetique** : il embarque sa propre config `.yemaya/` (workspace +
projet, **aucun secret**), il suffit du runtime de la stack pour l'executer.

| Exemple | Stack | Adaptateur | Runtime requis | Tests |
|---------|-------|-----------|----------------|-------|
| [`c-calc`](c-calc/) | C (lib. partagee) | `c-make` | `make` + `gcc` (MSYS2/MinGW ou Linux) | 5 (JSONL) |
| [`py-calc`](py-calc/) | Python | `python-stdlib` | `python` (>= 3.10) | 5 (unittest) |
| [`js-calc`](js-calc/) | JavaScript (pur) | `js-node` | `node` (>= 18) | 5 (node:assert) |
| [`node-calc`](node-calc/) | Node.js | `node-npm` | `node` (>= 18) | 5 (node:test) |

## Comment lancer un exemple

Chaque exemple est autonome. `cd` dedans et pointe `YEMAYA_HOME` vers son `.yemaya/` :

```sh
cd examples/c-calc
YEMAYA_HOME=.yemaya yemaya check --project calc       # valide l'env + l'adaptateur
YEMAYA_HOME=.yemaya yemaya build-test --project calc  # build + tests (attendu : VERT)
```

Sous Windows natif (cmd / PowerShell), defini la variable d'abord :

```powershell
$env:YEMAYA_HOME = ".yemaya"
yemaya build-test --project calc
```

La commande `run` (boucle multi-agents avec LLM) exige une section `[llm]` dans
`.yemaya/config.toml` — absente ici par defaut (voir le README principal).

## Note C/C++

L'exemple `c-calc` utilise le maitre de build `Make/` (Makefile + `setup`), dont la
**source de verite est le package** : `yemaya/templates/Make/` (embarque dans le
wheel). Les exemples ne le copient pas : yemaya le recupere au moment du build
(scratch) quand le workspace n'en porte pas. `yemaya init` l'installe egalement
dans un nouveau workspace (voir README principal, section "Le contrat `Make/`").

## Aucun secret

Aucun exemple ne contient de cle API, d'IP interne ou de nom de projet local. La
section `[llm]` est volontairement absente : `check` rapportera le LLM comme
" A VERIFIER " tant que tu n'ajoutes pas ta propre config `[llm]`.
