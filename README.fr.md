# yemaya

> **yemaya** — un pipeline multi-agents orienté objectifs qui compile un projet dans
> un espace isolé (scratch), exécute ses suites de tests, et (si vous l'y autorisez)
> fait relire le code par un LLM, corriger les défauts, et re-tester — jusqu'à ce
> qu'un objectif soit atteint.

Agnostique par conception : il fonctionne avec plusieurs **passerelles** de build
(C/C++ + le maître `Make/` embarqué, plus `js-node`, `js-npm`, `python-stdlib`)
et plusieurs **VCS** (SVN, Git).

---

## Ce qu'il fait

```
                ┌─────────────────────────────────────────────┐
                │                 yemaya run                  │
                └─────────────────────────────────────────────┘
   ┌────────────┐   ┌────────────┐   ┌────────────┐   ┌────────────┐
   │  baseline  │ → │   revue    │ → │   correct. │ → │  re-test   │
   │ build+test │   │   (LLM)    │   │   (LLM)    │   │ (scratch)  │
   └────────────┘   └────────────┘   └────────────┘   └────────────┘
         ↑                                                      │
         └────────────────── boucle jusqu'à objectif/stop ──────┘
```

À chaque itération : build dans un scratch frais → exécution des tests → revue LLM
des sources + échecs + warnings face à l'objectif → patch LLM pour le 1er défaut
bloquant → un **gate** (humain ou auto) le valide → application + re-test. Il
s'arrête quand l'objectif est atteint, qu'aucun défaut actionnable ne reste, qu'il
converge, ou que `--max-it` est atteint.

## Points forts

- **Aucune dépendance Python tierce.** Pile standard. Exige **Python ≥ 3.10**
  (pour `tomllib`).
- **Modulaire.** La base porte la CLI, la config, les passerelles, le scratch et le
  build/test. Les composants s'enregistrent via des groupes d'entry points :
  `yemaya.commands` (la commande `run`, du composant **`yemaya-agents`** —
  `pip install yemaya[agents]`) et `yemaya.adapters` (passerelles de build/test,
  ex. les futurs composants `yemaya-html` / `yemaya-php` / `yemaya-asm`).
- **Builds isolés.** Chaque build tourne dans un scratch jetable (les `bin/`,
  `tmp/`, `include/` générés ne sont jamais copiés) : un binaire ancien ne peut
  jamais masquer une reconstruction à jour.
- **Boucle LLM orientée objectif** avec un **gate** humain sur chaque patch par
  défaut (`--auto-approve` pour le contourner) et `--dry-run` (pas de commit VCS).
- **Observable.** Chaque étape est tracée (`[yemaya] build [i/n] …`, `test [i/n] …`,
  codes retour), et chaque `run` ajoute un journal JSON.
- **Builds multi-plateformes** pour **Linux** et **windows/POSIX** (MSYS2 / WSL).

---

## Installation

### Depuis PyPI / GitHub

```bash
pip install yemaya
# ajoute le composant boucle LLM (la commande `run`) :
pip install "yemaya[agents]"
# ou, directement depuis une remote git :
pip install "git+https://github.com/athoth-npm/yemaya.git"
```

### Depuis un checkout local (editable)

```bash
git clone https://github.com/athoth-npm/yemaya.git
cd yemaya
pip install -e .
```

Vous obtenez alors une commande `yemaya` sur votre `PATH`.

> Le maitre de build C/C++ est un **repo standalone** (`yemaya-make` —
> clone-le **en `Make/`**), pas une partie du package yemaya : il compile du
> C/C++ avec ou sans yemaya. Clone-le où tu veux, puis enregistre-le avec son
> installateur en une fois (`install.sh` / `install.bat`, ou `pip install
> `yemaya-make` + `yemaya-make install`) — voir le contrat de build ci-dessous.

> **Sans pip ?** Vous pouvez aussi l'exécuter sur place :
> `PYTHONPATH=/chemin/vers/yemaya python3 -m yemaya <commande> --project <nom>`

### Dépendances système (pour les passerelles C/C++ `c-master` et `c-make`)

| Besoin | Linux | windows/POSIX |
|---|---|---|
| Outil de build | `make` (GNU) | `make` MSYS2 |
| Compilateur | `gcc` / `g++` | `gcc` MinGW MSYS2 |
| Shell | `bash` | `bash` MSYS2 |
| Divers | `gawk` (`strtonum`), `md5sum` | `gawk`, `md5sum` MSYS2 |
| VCS | `svn` et/ou `git` | `svn` et/ou `git` |
| LLM | un endpoint compatible OpenAI (pour `run` / `check`) | idem |

Installez **MSYS2** sous Windows puis `pacman -S make mingw-w64-x86_64-gcc` (plus
les coreutils) pour la toolchain windows/POSIX. yemaya détecte automatiquement la
racine MSYS2 (`C:\msys64`, `C:\msys32`, …) et utilise un **duo bash+make cohérent**.

L'adaptateur générique `c-make` (projet avec son propre Makefile) n'a besoin que de `make` + `gcc` ; `bash`, `gawk` et `md5sum` sont requis par l'adaptateur `c-master` (le maitre de build `Make/`).

---

## Configuration

Deux fichiers TOML, sous le **dossier Yemaya home**. Home par défaut (sans
`YEMAYA_HOME`) :

| OS | Dossier home |
|---|---|
| Linux / macOS | `$HOME/.yemaya` |
| Windows | `%USERPROFILE%\.yemaya` |

À réorienter avec la variable d'environnement `YEMAYA_HOME` (tout chemin).

### Global — `<home>/.yemaya/config.toml`

```toml
workspace = "/home/user/share/Projects/work"   # racine qui contient les projets
build_on  = "local"        # "local" = build sur la machine qui tourne yemaya
                           # "linux" = legacy : tar du scratch par SSH vers [remote].host

[llm]
base_url = "http://192.0.2.10:8000/v1"   # tout endpoint compatible OpenAI
key      = "sk-your-api-key"
model    = ""               # vide = découvert via /v1/models

[remote]                    # ignoré si build_on = "local"
host    = "build-host.example"
scratch = "/tmp/yemaya_scratch"

[scratch]
root = ""                   # vide = dossier temp système (disque LOCAL par défaut)

[make]
home = ""                   # vide = resolu via YEMAYA_MAKE_HOME / MAKE_CMD
                           # (fixe une fois par install.sh / install.bat du repo Make)
```

> **Note Windows.** Le dossier home y est `%USERPROFILE%\.yemaya`. Fixez
> `YEMAYA_HOME` pour le déplacer. Gardez la racine du **scratch** sur un disque
> **local** : les exécutables PE construits sur un *lecteur réseau/monté* (ex.
> `U:\`) ne s'y exécutent souvent pas (« Permission denied »), alors que ça marche
> depuis un chemin local.

### Projet — `<home>/.yemaya/projets/<nom>.toml`

```toml
name    = "calc"
path    = "calc"               # répertoire sous le workspace
adapter = "c-master"          # c-master | c-make | js-node | js-npm | python-stdlib
vcs     = "none"               # svn | git | none
shared  = false                # true = gate VCS additionnel pour fichiers partagés

[build]
mode          = "debug"        # "debug" | "nodebug"
bits          = 64             # 32 | 64
steps         = [ ["calc","calc.so"], ["calc/test","test"] ]
test_bindir   = "calc/test/debug/bin"
test_binaries = [ "test_calc" ]

[test]
suites = [ "test/src/test_calc.c" ]

[agents]
max_retries = 2
```

> **`steps` est le champ à aligner sur le Makefile réel du projet.** Chaque entrée
> est `[dir, cible-make]` (dir relatif à la racine du workspace). Pour `calc`, la
> cible librairie se build d'abord, puis le module de test dans la même session shell.

---

## Le contrat de build (`Make/` + `TARGET_DEPS` + `MAKE_CMD`)

La passerelle C/C++ pilote un **Makefile maître gelé** qui vit **où tu le
poses** : le repo standalone `Make/`. yemaya le **référence**, ne l'embarque
jamais : `c-master` le localise dans cet ordre — variable d'environnement
`YEMAYA_MAKE_HOME`, puis `[make] home` dans la config globale (ecrite une fois
par install.sh / install.bat du repo Make), puis `MAKE_CMD` (si tu as deja source
`Make/setup`) — et le scratch le copie dans chaque build ; chaque etape de build
tourne alors dans son propre shell POSIX frais :

```
source Make/setup <mode> && make <cible>
```

(`Make/setup.bat` existe pour les sessions Windows natives legacy ; il n'est
**pas** utilisé par le chemin de build yemaya.) Le contrat :

1. `Make/setup <mode>` **exporte** une variable de session :
   ```sh
   export MAKE_CMD="@make --no-print-directory -f <Make>/Makefile \"TARGET_DEPS=$^\""
   ```
   `$^` n'est **pas** un paramètre bash — bash le laisse littéral, si bien que make
   l'étend comme variable automatique « prérequis » dans chaque recette.
2. Chaque Makefile **projet** délègue au maître via `$(MAKE_CMD)` :
   ```make
   calc.so:
   	$(MAKE_CMD) calc.so "SRC=main.c calc_ops.c" "MANIFEST=calc_ops.h"
   ```
3. Le maître traduit `TARGET_DEPS` en options compilateur/linker :
   - deps `include/*.h` → `-I…` (et copie les headers externes `…/src/*.h` → `…/include/*.h`)
   - deps `…/bin/*.so` → `-L…` + `-l<name><bits>` (et build d'abord le projet dépendant)
   - génère un header public dans `include/` avec un `__OWNER__` calculé (MD5)
   - émet les artefacts `bin/<name><bits>` et `bin/lib<name><bits>.so`

> **Changement cassant (2026) :** les variables legacy `IDIR` / `LDIR` et le build
> implicite `Common` sont **supprimés** du maître. `TARGET_DEPS` (prérequis plain)
est le seul contrat de dépendances. Référence complète : le
> son README (le repo Make : `README.md` / `README.fr.md`).

La variable étant un export de **session**, chaque étape de build tourne dans son
propre shell (`source Make/setup <mode> && … && make <cible>`). Le nom est
**`MAKE_CMD`** (et non `MAKE`) exprès : auto-documentant, et il n'**écrase pas** la
variable intégrée `$(MAKE)` de make (que le maître utilise encore pour sa propre
récursion de sous-répertoires).

> **windows/POSIX :** les `.so` produits par gcc sont des DLL PE, et le `ld` MinGW
> ne résout `-l<name>` que contre une bibliothèque d'import. Le maître émet donc un
> `lib<name><bits>.a` compagnon à côté de chaque `.so` (gated sur `MAKE_PE_LIBS`,
> no-op sous Linux natif).

---

## Commandes

`yemaya --help` donne la liste complète des options.

| Commande | LLM ? | Rôle |
|---|---|---|
| `init` | non | Onboarding interactif d'un **nouveau** projet : écrit `<home>/.yemaya/projets/<nom>.toml` et une section technique dans le `AGENTS.md` du projet (passerelle + VCS, avec valeurs par défaut). |
| `check --project X` | probe seule | Valide l'environnement : workspace, dossier projet, `AGENTS.md`, passerelle, VCS, LLM (modèle servi), SSH. Diagnostic — pas de build. |
| `build-test --project X` | **non** | Build dans un scratch frais + exécution des suites. Affiche le log, un JSON `{results, summary, failures}` et la ligne de resultat (localisee : `RESULTAT : VERT/ROUGE` sur OS francais, `RESULT : GREEN/RED` sinon ; forcer avec `YEMAYA_LANG=fr|en`). Code de sortie `0`/`1`. |
| `run --project X` | **oui** | Le cycle complet orienté objectif (baseline → revue → correctif → gate → re-test). **Fourni par le composant `yemaya-agents`** (installer avec `pip install yemaya[agents]`). |

### Exemples

```bash
# Onboarder un nouveau projet (interactif)
yemaya init

# Diagnostiquer l'environnement
yemaya check --project calc

# Build + test seulement (sans LLM) — le moyen le plus rapide de voir VERT/ROUGE
yemaya build-test --project calc

# Cycle LLM complet : stop quand plus de bug critique, sans commit
yemaya run --project calc --max-it 5 --goal-type zero_critical_bugs --dry-run

# Vérifier une fonctionnalité, périmètre restreint, patches auto-validés
yemaya run --project calc --goal-type feature_verified --feature "ops" \
     --file src/calc_ops.c --severity critical --auto-approve
```

Options de `run` : `--max-it` (itérations), `--goal-type {zero_critical_bugs,
feature_verified}`, `--feature` (requis pour `feature_verified`), `--severity`
(répétable, défaut `critical`), `--file` (répétable, restreint le périmètre
d'analyse), `--dry-run` / `--no-dry-run` (commit VCS), `--auto-approve` (saute le
gate), `--non-interactive` (pas de wizard).

**Raisons de STOP :** objectif atteint · aucun défaut actionnable · convergence
(un défaut traité réapparaît) · `max-it` atteint.

---

## Plateformes

- **Linux** (référence) : `make` + `gcc` + `bash` natifs. Validé de bout en bout.
- **windows/POSIX** (MSYS2 / WSL) : yemaya détecte la racine MSYS2 et exécute un
  **duo bash+make cohérent**. La branche POSIX du maître est forcée (`OS` effacé
  dans le shell enfant) pour produire les artefacts `.so`/`.exe` par la toolchain
  POSIX, et un `.a` compagnon est émis pour le lien PE.

> Le chemin **Windows natif** (make sans shell POSIX) n'est qu'un repli documenté ;
> il ne propage pas `MAKE_CMD`, donc un build complet n'est pas attendu. Utilisez
> MSYS2 ou WSL sous Windows.

---

## Dépannage

| Symptôme | Cause / solution |
|---|---|
| `make <cible>` → « No rule to make target » | `steps` du TOML projet ne correspond pas aux cibles réelles du Makefile. Les aligner. |
| `$(MAKE_CMD)` vide dans une recette / `X: command not found` | Runtime MSYS croisé (ex. Git Bash qui pilote un `make` MSYS2). yemaya sélectionne désormais un bash MSYS2 cohérent ; si vous le pilotez à la main, utilisez le même runtime pour bash et make. |
| `Cannot create temporary file in C:\WINDOWS\` (gcc MSYS2) | Fixer `TMPDIR`/`TMP`/`TEMP` vers un dossier local ecritable (ex. `/tmp`). |
| `ld: cannot find -l<name>` (MSYS2) | Le `.a` compagnon est manquant — vérifier que `PE_LIB_COPY` du maître a tourné (MinGW détecté via `gcc -dumpmachine`). |
| Binaire de test `Permission denied` sur un lecteur monté/réseau | Les exécutables PE ne s'exécutent pas depuis un partage réseau. Garder la racine scratch sur un disque **local** (`[scratch] root`). |
| `llm : ECHOUE` dans `check` | `base_url`/`key` erronés, ou endpoint hors ligne. `build-test` n'a pas besoin du LLM. |
| `build-test` lent/silencieux sous Windows | Imports à froid + copie scratch sur un partage réseau = lent ; prévoir des timeouts généreux. La copie scratch est le coût dominant. |

---

## Arborescence du projet

```
yemaya/
  __main__.py        # point d'entrée (yemaya.__main__:main)
  orchestrator.py    # CLI, commandes (init/check/build-test/run), boucle de run
  config.py          # chargement TOML global + projet (sensible à YEMAYA_HOME)
  builders.py        # pont build/test vers les passerelles de stack
  scratch.py         # scratch isolé (copie le maître Make/ référencé + frères référencés)
  rapport.py         # parsing des résultats de tests + warnings (VERT/ROUGE ou GREEN/RED)
  i18n.py            # detection de la langue d'affichage (fr si OS francais, sinon en ; YEMAYA_LANG)
  commands.py        # découverte des commandes externes (entry points yemaya.commands)
  init_proj.py       # wizard d'onboarding interactif
  adapters/          # c-master, c-make, js-node, js-npm, python-stdlib (+ externes via le groupe d'entry points `yemaya.adapters`)
  (composants : yemaya-agents fournit la commande `run` via entry points ; le maître
   de build C/C++ est le repo standalone Make/ — référencé via YEMAYA_MAKE_HOME / [make] home)
  vcs/               # svn, git (+ base)
```

## Licence

Copyright (c) Romain Légault. Voir le dépôt pour les termes.
