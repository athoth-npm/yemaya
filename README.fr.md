# yemaya

> **yemaya** — un pipeline multi-agents orienté objectifs : il construit un projet
> dans un espace scratch isolé, exécute ses suites de tests, puis (si tu l'autorises)
> fait réviser le code par un LLM, corrige les défauts et re-teste — jusqu'à atteinte
> de l'objectif.

Agnostique par conception : il fonctionne sur des **adaptateurs** de build (C/C++ +
`Make/`, et adaptateurs JS / Node / Python) et des **VCS** (SVN, Git).

**Commence ici :** le répertoire [`examples/`](examples/) embarque quatre projets
autonomes et executables — un par stack. Chaque fonctionnalité ci-dessous est
démontrée en exécutant l'un d'eux.

---

## Démarrage rapide (l'exemple `c-calc`, de bout en bout)

Clone le dépôt, puis lance l'exemple C/C++ depuis son propre dossier :

```bash
git clone https://github.com/<you>/yemaya.git
cd yemaya/examples/c-calc

# valide l'environnement + l'adaptateur (pas de LLM requis)
YEMAYA_HOME=.yemaya yemaya check --project calc

# build + tests — attendu : RESULTAT : VERT
YEMAYA_HOME=.yemaya yemaya build-test --project calc
```

Sortie attendue :

```
workspace : . OK
projet    : calc OK
AGENTS.md : OK
passerelle: c_make — OK
...
[yemaya] build [1/2] (calc) $ make calc.so
[yemaya] build [1/2] (calc) rc=0
[yemaya] build [2/2] (calc/test) $ make test
[yemaya] build [2/2] (calc/test) rc=0
[yemaya] test [1/1] test_calc (bindir=calc/test/debug/bin)
[yemaya] test [1/1] test_calc rc=0
RESULTAT : VERT
```

Sous Windows natif (cmd / PowerShell), définis la variable d'abord :

```powershell
$env:YEMAYA_HOME = ".yemaya"
yemaya build-test --project calc
```

Chaque exemple est **hermétique** : il embarque sa config `.yemaya/` (workspace +
projet, **aucun secret**), la seule prérequis est le runtime de la stack. Voir
[`examples/README.md`](examples/README.md) pour le tableau complet et les notes par stack.

---

## Ce qu'il fait

```
                ┌─────────────────────────────────────────────┐
                │                 yemaya run                  │
                └─────────────────────────────────────────────┘
   ┌────────────┐   ┌────────────┐   ┌────────────┐   ┌────────────┐
   │  baseline  │ → │   revue    │ → │  correctif │ → │  re-test   │
   │ build+test │   │  (LLM)     │   │  (LLM)     │   │  (scratch) │
   └────────────┘   └────────────┘   └────────────┘   └────────────┘
         ↑                                                      │
         └────────────────── boucle jusqu'objectif / stop ──────┘
```

Chaque itération : build dans un scratch frais → tests → le LLM révise les sources +
échecs + warnings face à l'objectif → le LLM produit un patch pour le premier défaut
bloquant → une **gate** (humaine ou auto) l'approuve → application + re-test. Ça
s'arrête quand l'objectif est atteint, qu'il ne reste aucun défaut actionnable, qu'il
converge, ou que `--max-it` est atteint.
(Voir [La boucle run](#la-boucle-run) pour le schéma complet et détaillé.)

**Sur `c-calc` :** plante un bug (fais `calc_add` retourner `a - b`), puis lance le
cycle avec `--dry-run --auto-approve`. La revue LLM rapporte
`REV-001 src/calc_ops.c:4 — calc_add uses subtraction instead of addition`, le patch
corrige, le re-test passe VERT, et le run s'arrête (convergence). Le workspace reste
intact (`--dry-run` ne committe pas).

---

## Comment tout s'articule

Trois choses restent indépendantes — c'est cette séparation qui rend yemaya portable :

1. **yemaya** — l'outil. Un paquet Python, distribué via **GitHub / pip**.
2. **Ton workspace** — un répertoire qui contient le maître de build `Make/` et un ou
   plusieurs projets.
3. **Le VCS des projets** — chaque projet est sa propre copie de travail (son propre
   repo **SVN** en interne, Git, ou aucun).

### La structure du workspace

```
~/.yemaya/                        # dossier Yemaya (config seulement — pas de source)
  config.toml                     #   workspace + build_on + [llm]
  projets/<name>.toml             #   config par projet (adapter, vcs, steps…)
  cycles/<name>.json              #   journaux de run (ajoutés par `run`)

<workspace>/                      # ex. /home/user/share/Projects/work
  Make/                           # maitre de build (Makefile, setup, setup.bat, include/)
  Common/                         # headers globaux (le cas échéant)
  ProjA/                          # un projet = une copie de travail VCS (son propre repo SVN)
  ProjB/
```

### D'où vient le maitre `Make/`

Un maître, **une seule source de vérité** : `yemaya/templates/Make/` dans le package.
Rien n'est dupliqué à la main :

```mermaid
flowchart TD
    T["yemaya/templates/Make/ — dans le wheel (source de verite du package)"]
    W["workspace/Make/ — workspaces internes : son propre repo SVN"]
    S["scratch/Make/ — copie de build jetable"]
    T -- "yemaya init : l'installe s'il est absent" --> W
    W -- "le scratch copie le maitre du workspace" --> S
    T -- "repli si le workspace n'a pas de Make/" --> S
```

- **Utilisateur externe** (pip / clone) : le workspace n'a généralement pas de
  `Make/`. `yemaya init` l'installe depuis le template ; tout build le récupère du
  template dans le scratch s'il est manquant. `pip install` seul suffit pour C/C++.
- **Workspace interne** : le `Make/` du workspace (son repo SVN) **est** la source de
  vérité — le scratch copie de là ; le template du package n'est qu'un repli.

> **Note de synchronisation (interne) :** le `yemaya/templates/Make/` du package est
> un instantané du maître SVN `Make`. Quand le contrat SVN évolue, rafraîchir le
> template pour que les utilisateurs externes aient le même maître.

### GitHub (l'outil) vs SVN (les projets)

```mermaid
flowchart LR
    GH["GitHub / PyPI — l'outil yemaya"]
    subgraph SVN["Infrastructure interne (SVN)"]
        RM["repo Make — le maitre"]
        R1["repo ProjA"]
        R2["repo ProjB"]
    end
    GH -- "pip install / git clone" --> M["ta machine"]
    RM -- "svn checkout" --> M
    R1 -- "svn checkout" --> M
    R2 -- "svn checkout" --> M
    M -- "run : patch + svn commit, par projet" --> R1
```

- **GitHub / PyPI** héberge **l'outil** (ce dépôt). Versionné en git, installé avec
  `pip`.
- **SVN** héberge **les projets** (et le maitre `Make/` en interne). Chaque projet est
  son propre repo/copie de travail ; le toml du projet porte `vcs = "svn"`, et chaque
  patch approuvé est commité par `svn commit` **dans le répertoire du projet** — c'est
  à dire dans le repo de ce projet.
- Les deux ne se melangent jamais : yemaya ne pousse jamais sur GitHub en ton nom, et
  l'historique des projets reste en SVN.

---

## Points forts

- **Zéro dépendance Python tierce.** Pur standard library. Exige **Python ≥ 3.10**
  (pour `tomllib`).
- **Builds isolés.** Chaque build tourne dans un scratch jetable (les `bin/`, `tmp/`,
  `include/` générés ne sont jamais copiés) : un binaire ancien ne peut jamais masquer
  une reconstruction à jour.
- **Boucle LLM orientée objectif** avec une **gate** humaine sur chaque patch par
  défaut (`--auto-approve` pour bypasser), et `--dry-run` (pas de commit VCS).
- **Observable.** Chaque étape est tracée (`[yemaya] build [i/n] …`, `test [i/n] …`,
  codes retour), et chaque `run` ajoute un journal JSON.
- **Builds multi-plateformes** pour **Linux** et **windows/POSIX** (MSYS2 / WSL).

---

## Installation

### Depuis PyPI / GitHub

```bash
pip install yemaya
# ou directement depuis un remote git :
pip install "git+https://github.com/<you>/yemaya.git"
```

### Depuis un checkout local (editable)

```bash
git clone https://github.com/<you>/yemaya.git
cd yemaya
pip install -e .
```

Tu as alors une commande `yemaya` sur ton `PATH`. Le maitre de build `Make/` vit
**en un seul endroit : `yemaya/templates/Make/` dans le package** (source de verite
unique) — `pip install` seul suffit pour C/C++. Les builds recuperent le maitre depuis
ce template quand le workspace n'a pas de `Make/` (c'est ainsi que tournent les
exemples) ; `yemaya init` peut egalement l'installer dans un nouveau workspace.

> **Sans pip ?** Tu peux aussi l'exécuter sur place :
> `PYTHONPATH=/chemin/vers/yemaya python3 -m yemaya <commande> --project <nom>`

### Dépendances système (par stack)

| Stack | Runtime requis |
|---|---|
| C/C++ (`c_make`) | `make` (GNU) + `gcc` + `bash` + `gawk` + `md5sum` — MSYS2 sous Windows |
| Python (`python`) | `python` ≥ 3.10 |
| JavaScript (`js_pure`) | `node` ≥ 18 |
| Node.js (`nodejs`) | `node` ≥ 18 |
| VCS | `svn` et/ou `git` |
| LLM (`run` / `check`) | un endpoint compatible OpenAI |

Installe **MSYS2** sous Windows et `pacman -S make mingw-w64-x86_64-gcc` (+ coreutils)
pour la toolchain windows/POSIX. yemaya auto-détecte la racine MSYS2 (`C:\msys64`,
`C:\msys32`, …) et utilise une paire bash+make **cohérente** issue de celle-ci.

---

## Configuration

Deux fichiers TOML, sous le **dossier Yemaya** (par défaut `~/.yemaya`, à surcharger
avec la variable d'environnement `YEMAYA_HOME`). Les exemples posent
`YEMAYA_HOME=.yemaya` pour être autonomes.

### Global — `config.toml`

```toml
workspace = "/home/user/share/Projects/work"   # racine contenant les projets
build_on  = "local"        # "local" = build sur la machine qui lance yemaya
                           # "linux" = legacy : tar le scratch par SSH vers [remote].host

[llm]
base_url = "http://192.0.2.10:8000/v1"         # ton endpoint compatible OpenAI
key      = "sk-your-api-key"
model    = ""               # vide = auto-découvert via /v1/models
timeout  = 1800             # les gros modèles sont lents sur les gros prompts

[remote]                    # ignoré si build_on = "local"
host    = "build-host.example"
scratch = "/tmp/yemaya_scratch"

[scratch]
root = ""                   # vide = temp système (disque LOCAL). À surcharger pour déplacer.
```

> **Note Windows.** `~/.yemaya` résout à `%USERPROFILE%\.yemaya`. Pose `YEMAYA_HOME`
> pour le déplacer. Garde le **scratch** sur un disque **local** : les exécutables PE
> et les fichiers objets `gcc` ne peuvent souvent pas être créés/exécutés sur un
> lecteur *réseau/monté* (ex. `U:\`), alors qu'ils fonctionnent depuis un chemin local.
> Le défaut (temp système) est toujours local.

### Projet — `projets/<name>.toml`

Depuis `examples/c-calc/.yemaya/projets/calc.toml` :

```toml
name   = "calc"
path   = "calc"              # dossier sous le workspace
adapter = "c_make"
vcs    = "none"              # "svn" | "git" | "none"
shared = true

[build]
mode          = "debug"      # "nodebug" | "debug"
bits          = 64           # 32 | 64
steps         = [ ["calc","calc.so"], ["calc/test","test"] ]
test_bindir   = "calc/test/debug/bin"
test_binaries = [ "test_calc" ]

[test]
suites = [ "test/src/test_calc.c" ]

[agents]
max_retries    = 2
```

> **`steps` est le champ à aligner sur le Makefile réel du projet.** Chaque entrée est
> `[dir, cible-make]` (dir relatif à la racine du workspace). Pour `calc`, la lib se
> construit d'abord (`calc.so`), puis le module de test (`calc/test` → `test`).

---

## Le contrat de build (`Make/` + `TARGET_DEPS` + `MAKE_CMD`)

L'adaptateur C/C++ pilote un **maitre Makefile gelé** (`Make/Makefile`) + un script
`Make/setup` (POSIX) / `Make/setup.bat` (Windows). La **source de verite unique** du
maitre est `yemaya/templates/Make/` dans le package : quand le workspace n'a pas de
`Make/`, les builds le recuperent depuis le template (ainsi tournent les exemples) ;
`yemaya init` peut egalement l'installer dans un nouveau workspace.

### Comment `MAKE_CMD` fonctionne

```mermaid
flowchart TD
    A["Make/setup <mode> — sourcé dans un shell FRAIS par étape de build"]
    B["export MAKE_CMD = make -f <Make>/Makefile 'TARGET_DEPS=$^'"]
    C["Makefile projet — calc.so:  $(MAKE_CMD) calc.so 'SRC=calc_ops.c'"]
    D["sous-make relit le MAITRE avec TARGET_DEPS = les prerequis de la regle"]
    E["maitre : deps include/*.h → -I<dir>"]
    F["maitre : deps …/bin/*.so → -L<dir> + -l<name><bits>"]
    G["maitre : genere include/<hdr> (header public, __OWNER__)"]
    H["maitre : emet bin/<name><bits>, bin/lib<name><bits>.so"]
    A --> B --> C --> D
    D --> E
    D --> F
    D --> G
    D --> H
```

Points clés :

- `$^` n'est **pas** un paramètre bash — bash le laisse littéral, c'est **make** qui
  l'étend comme variable automatique "prérequis" dans chaque recette.
- La variable est un **export de session**, chaque étape de build tourne donc dans son
  own shell (`source Make/setup <mode> && … && make <cible>`). C'est pourquoi le toml
  liste `steps` en séquence : `[["calc","calc.so"], ["calc/test","test"]]`.
- Le nom est **`MAKE_CMD`** (pas `MAKE`) volontairement : auto-documentant, et
  n'**écrase pas** la variable built-in `$(MAKE)` de make (que le maitre utilise encore
  pour sa propre récursion).

Sur les fichiers de `c-calc` :

1. `c-calc/calc/Makefile` délègue au maitre :
   ```make
   calc.so:
   	$(MAKE_CMD) calc.so "SRC=calc_ops.c" "MANIFEST=calc_ops.h"
   ```
   et `c-calc/calc/test/Makefile` :
   ```make
   test: ../debug/bin/calc.so ../include/calc_ops.h
   	$(MAKE_CMD) test_calc "SRC=test_calc.c"
   ```
2. Le maitre transforme `TARGET_DEPS` en flags compilateur/linker :
   - deps `include/*.h` → `-I…` (et copie les headers externes `…/src/*.h` → `…/include/*.h`)
   - deps `…/bin/*.so` → `-L…` + `-l<name><bits>` (le test lie donc `libcalc64.so`)
   - génère un header public dans `include/` avec un `__OWNER__` calculé (MD5)
   - émet les artefacts `bin/<name><bits>` et `bin/lib<name><bits>.so`

> **windows/POSIX :** les `.so` produits par gcc sont des DLL PE, et `ld` MinGW ne
> résout `-l<name>` que contre une import library. Le maitre émet donc un
> `lib<name><bits>.a` compagnon à côté de chaque `.so` (gated sur `MAKE_PE_LIBS`,
> no-op sous Linux natif).

---

## Adopter un projet existant

yemaya **adopte** un projet existant — il ne l'écrit jamais :

```
1  yemaya init --workspace <ws> --project <name> --adapter c_make --vcs svn
      → mode "adoption" : les sources et Makefile existants sont CONSERVÉS
      → écrit ~/.yemaya/projets/<name>.toml
      → ajoute une section technique dans <name>/AGENTS.md
2  aligner `steps` du toml sur les cibles réelles du Makefile
      (init le signale quand le Makefile pré-existe ; chaque entrée est [dir, cible])
3  yemaya check --project <name>        → env, adaptateur, VCS, LLM
4  yemaya build-test --project <name>   → baseline VERT/ROUGE (sans LLM)
5  yemaya run --project <name>          → le cycle orienté objectif
```

Le `AGENTS.md` du projet est lu par les agents LLM (revue + correctif) — y écrire
l'objectif, les fichiers protégés et les contraintes.

---

## Commandes

`yemaya --help` pour la liste complète des options.

| Commande | LLM ? | Rôle |
|---|---|---|
| `init` | non | Onboard d'un **nouveau** projet (ou **adoption** d'un existant) : écrit `projets/<name>.toml`, installe `Make/` (C/C++, si absent), et une section technique dans `AGENTS.md` du projet. |
| `check --project X` | probe only | Valide l'environnement : workspace, dossier projet, `AGENTS.md`, adaptateur, VCS, LLM (modèle servi), SSH. Diagnostic — pas de build. |
| `build-test --project X` | **non** | Build dans un scratch frais + exécute les suites de tests. Affiche le log, un JSON `{results, summary, failures}` et `RESULTAT : VERT/ROUGE`. Code sortie `0`/`1`. |
| `run --project X` | **oui** | Le cycle complet orienté objectif (baseline → revue → correctif → gate → re-test → commit). |

### Lancer les exemples

```bash
cd examples/c-calc
YEMAYA_HOME=.yemaya yemaya check --project calc        # diagnostic
YEMAYA_HOME=.yemaya yemaya build-test --project calc   # build + test (VERT)

# cycle LLM complet (exige [llm] dans .yemaya/config.toml) : pas de commit, auto-approve
YEMAYA_HOME=.yemaya yemaya run --project calc --max-it 3 --dry-run --auto-approve
```

Options de `run` : `--max-it` (itérations), `--goal-type {zero_critical_bugs,
feature_verified}`, `--feature` (requis pour `feature_verified`), `--severity`
(répétable, défaut `critical`), `--file` (répétable, restreint le périmètre d'analyse),
`--dry-run` / `--no-dry-run` (commit VCS), `--auto-approve` (saute la gate),
`--non-interactive` (pas de wizard).

---

## La boucle run

Chaque itération, étape par étape :

```mermaid
flowchart TD
    A["1 · baseline — scratch frais : build + test → VERT/ROUGE, echecs, warnings"]
    B["2 · revue (LLM) — sources + echecs + warnings + objectif + AGENTS.md → constats"]
    C{"3 · objectif atteint ?"}
    D["4 · correctif (LLM) — patch unifié du 1er constat bloquant"]
    E{"5 · gate — 'appliquer + commit ? [o/N]' (humaine, ou --auto-approve)"}
    F["6 · essai — patch dans un scratch d'ESSAI → re-test"]
    G{"VERT ?"}
    H["feedback au LLM → nouvel essai (max_retries)"]
    I["7 · commit — patch + svn commit dans la copie de travail (sauté avec --dry-run)"]
    J["8 · journal (cycles/<name>.json) → itération suivante"]
    Z["STOP — entrée de journal"]
    A --> B --> C
    C -- oui --> Z
    C -- non --> D --> E
    E -- refusé --> Z
    E -- approuvé --> F --> G
    G -- non --> H --> D
    G -- oui --> I --> J
    J -. "jusqu'à max-it" .-> A
```

Notes :

- Les builds sont **isolés** : la baseline et l'essai utilisent chacun un scratch
  jetable (projet + maitre `Make/` copiés). Le workspace n'est modifié que par un
  patch validé.
- `--dry-run` saute entièrement l'étape 7 (pas de commit VCS) — le moyen le plus sûr
  d'explorer.
- **Raisons de stop :** objectif atteint · aucun constat actionnable · convergence
  (un constat traité réapparaît) · `max-it` atteint.

---

## Stacks

| Stack | Exemple | Build | Test |
|---|---|---|---|
| C/C++ | [`c-calc`](examples/c-calc/) | maitre `Make/` + `TARGET_DEPS` | JSONL du binaire de test |
| Python | [`py-calc`](examples/py-calc/) | `compileall` (syntaxe) | `unittest` (stdlib, via `test_cmd`) |
| JavaScript | [`js-calc`](examples/js-calc/) | `node --check` par fichier | `node <file>` (`node:assert`), JSONL |
| Node.js | [`node-calc`](examples/node-calc/) | `package.json` / `test_cmd` | `node --test` (built-in, Node ≥ 18, offline) |

L'adaptateur Python supporte le placeholder `{python}` dans `build_cmd`/`test_cmd`,
substitué par l'interpréteur réel — un TOML comme
`test_cmd = "{python} -m unittest discover -s tests -v"` est donc portable entre
Windows (`py`) et Linux (`python3`).

---

## Plateformes

- **Linux** (référence) : `make` + `gcc` + `bash` natifs. Validé de bout en bout.
- **windows/POSIX** (MSYS2 / WSL) : yemaya auto-détecte la racine MSYS2 et fait tourner
  une paire bash+make **cohérente** issue de celle-ci. La branche POSIX du maitre est
  forcée (`OS` vidé dans le shell enfant) pour que les artefacts `.so`/`.exe` soient
  produits par la toolchain POSIX, et un `.a` compagnon est émis pour le lien PE.

> Le chemin **Windows natif** (make sans shell POSIX) est un repli documenté seulement ;
> il ne propage pas `MAKE_CMD`, un build complet n'y est pas attendu. Utilise MSYS2 ou
> WSL sous Windows.

---

## Dépannage

| Symptôme | Cause / correction |
|---|---|
| `make <cible>` → "No rule to make target" | `steps` du TOML projet ne correspondent pas aux cibles réelles du Makefile. Aligner. |
| `$(MAKE_CMD)` vide dans une recette / `X: command not found` | Runtime MSYS croisé (ex. Git Bash pilotant un `make` MSYS2). yemaya auto-sélectionne un bash MSYS2 cohérent ; si tu pilotes à la main, utilise le même runtime pour bash et make. |
| `Cannot create temporary file in C:\WINDOWS\` (gcc MSYS2) | Pose `TMPDIR`/`TMP`/`TEMP` sur un rép local writable (ex. `/tmp`). |
| `ld: cannot find -l<name>` (MSYS2) | Le `.a` compagnon manque — vérifie que `PE_LIB_COPY` du maitre a tourné (MinGW détecté via `gcc -dumpmachine`). |
| `gcc` → "can't create … .o: Invalid argument" | Le scratch est sur un lecteur réseau/monté. Garde `[scratch] root` sur un disque **local** (défaut = temp système). |
| Binaire de test `Permission denied` sur lecteur monté/réseau | Les exécutables PE ne s'exécutent pas depuis un share réseau. Garde la racine scratch sur un disque **local**. |
| `llm : NON CONFIGURE` dans `check` | Pas de section `[llm]`. Ajoute-la (voir Configuration). `build-test` n'a pas besoin du LLM. |
| `llm : ECHOUE` dans `check` | `base_url`/`key` faux, ou l'endpoint est down. |
| `python` introuvable (adaptateur Python) | Utilise le placeholder `{python}` dans `test_cmd`/`build_cmd` (substitué par l'interpréteur réel). |
| Appel LLM de `run` en timeout | Le modèle est lent sur les gros prompts de correctif. Augmente `[llm] timeout`. |

---

## Arborescence

```
yemaya/
  __main__.py        # point d'entrée (yemaya.__main__:main)
  orchestrator.py    # CLI, commandes (init/check/build-test/run), boucle run
  config.py          # chargement TOML global + projet (YEMAYA_HOME aware)
  builders.py        # pont build/test vers les adaptateurs de stack
  scratch.py         # scratch isolé (projet + maitre Make/ + frères référencés)
  rapport.py         # parsing résultats + warnings, VERT/ROUGE
  gates.py           # gates de patch (humaine/auto)
  patch.py           # application de patch
  llm.py             # client HTTP léger compatible OpenAI/Ollama (urllib)
  init_proj.py       # onboarding (CLI + wizard)
  adapters/          # c_make, js_pure, nodejs, python_proj (+ base)
  agents/            # review, coder, tester (agents LLM)
  vcs/               # svn, git, none (+ base)
  templates/Make/    # le maitre de build C/C++ — source de verite du package
examples/
  c-calc/ py-calc/ js-calc/ node-calc/   # exemples autonomes et executables
doc/                 # documentation HTML (en + fr)
```

## Licence

Copyright (c) Romain Légault. Voir le dépôt pour les termes.
