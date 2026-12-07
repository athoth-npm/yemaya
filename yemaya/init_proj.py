## @file init_proj.py
#  @brief Initialisation et onboarding interactif ou piloté par CLI d'un projet pour Yemaya.
#  @details Prend en charge les passerelles c-master (fabrique), c-make (generique), js-node, js-npm et python-stdlib ainsi que le choix
#           du VCS (svn, git, none). Déduit des valeurs par défaut quand c'est pertinent,
#           affiche [défaut] pour validation par ENTREE et met à jour AGENTS.md.
#  @author Romain Légault
#  @version 0.4.0
#  @copyright (c) Copyright Romain Légault. Tous droits réservés.

from __future__ import annotations

import argparse
from pathlib import Path
import sys

from . import config as Cfg
from .adapters import normalize_adapter

## @var MARKER_START
#  @brief Balise d'ouverture de la section technique générée dans AGENTS.md.
MARKER_START = "<!-- BEGIN YEMAYA ONBOARDING -->"

## @var MARKER_END
#  @brief Balise de fermeture de la section technique générée dans AGENTS.md.
MARKER_END = "<!-- END YEMAYA ONBOARDING -->"


## @brief Demande une chaîne dans le wizard ; ENTREE valide la valeur par défaut si présente.
#  @param prompt Libellé de la question.
#  @param default Valeur proposée entre crochets (None = aucune proposition).
#  @param required Si True, interdit une réponse vide lorsqu'il n'y a pas de défaut.
#  @param validator Fonction optionnelle (valeur) -> (ok: bool, message_erreur: str).
#  @return Chaîne validée.
def _ask_str(
    prompt: str,
    default: str | None = None,
    *,
    required: bool = False,
    validator=None,
) -> str:
    while True:
        hint = f" [{default}]" if default not in (None, "") else " [obligatoire]" if required else " []"
        raw = input(f"{prompt}{hint}: ").strip()
        if raw == "":
            if default is not None and default != "":
                val = default
            elif required:
                print("  -> Champ obligatoire : aucune valeur par défaut proposée, veuillez saisir une valeur.")
                continue
            else:
                val = ""
        else:
            val = raw

        if validator is not None:
            ok, err = validator(val)
            if not ok:
                print(f"  -> Invalide : {err}")
                continue
        return val


## @brief Demande un entier dans le wizard avec proposition [défaut] validée par ENTREE.
#  @param prompt Libellé de la question.
#  @param default Entier proposé par défaut.
#  @param choices Tuple optionnel de valeurs autorisées.
#  @param min_val Borne inférieure optionnelle (incluse).
#  @return Entier validé.
def _ask_int(
    prompt: str,
    default: int,
    *,
    choices: tuple[int, ...] | None = None,
    min_val: int | None = None,
) -> int:
    while True:
        raw = input(f"{prompt} [{default}]: ").strip()
        if raw == "":
            val = default
        else:
            try:
                val = int(raw)
            except ValueError:
                print("  -> Veuillez saisir un entier valide (ou ENTREE pour garder la valeur par défaut).")
                continue
        if choices is not None and val not in choices:
            print(f"  -> Valeurs autorisées : {', '.join(str(c) for c in choices)}.")
            continue
        if min_val is not None and val < min_val:
            print(f"  -> La valeur doit être supérieure ou égale à {min_val}.")
            continue
        return val


## @brief Demande un choix dans une liste avec [défaut] validé par ENTREE.
#  @param prompt Libellé de la question.
#  @param choices Liste des choix possibles.
#  @param default Choix par défaut.
#  @return Choix sélectionné.
def _ask_choice(prompt: str, choices: list[str], default: str) -> str:
    labels = [f"[{c}]" if c == default else c for c in choices]
    while True:
        raw = input(f"{prompt} ({'/'.join(labels)}): ").strip()
        if raw == "":
            return default
        if raw in choices:
            return raw
        print(f"  -> Choix invalide. Options : {', '.join(choices)}.")


## @brief Demande un booléen avec [o] ou [n] validé par ENTREE.
#  @param prompt Libellé de la question.
#  @param default Booléen par défaut.
#  @return Booléen sélectionné.
def _ask_bool(prompt: str, default: bool) -> bool:
    default_tag = "[o]/n" if default else "o/[n]"
    while True:
        raw = input(f"{prompt} ({default_tag}): ").strip().lower()
        if raw == "":
            return default
        if raw in ("o", "oui", "y", "yes", "1", "true"):
            return True
        if raw in ("n", "non", "no", "0", "false"):
            return False
        print("  -> Répondez par 'o' ou 'n' (ou ENTREE pour la valeur par défaut).")


## @brief Demande une liste de chaînes (virgules/espaces) avec [défaut] validé par ENTREE.
#  @param prompt Libellé de la question.
#  @param default Liste par défaut.
#  @return Liste nettoyée.
def _ask_list(prompt: str, default: list[str] | None = None) -> list[str]:
    base = default or []
    shown = ", ".join(base)
    raw = input(f"{prompt} [{shown}]: ").strip()
    if raw == "":
        return list(base)
    return [tok.strip() for part in raw.split(",") for tok in part.split() if tok.strip()]


## @brief Valide qu'un chemin de workspace existe et est un répertoire.
#  @param path_str Chemin saisi.
#  @param adapter Passerelle sélectionnée.
#  @return Tuple (est_valide, message_erreur).
def _validate_workspace(path_str: str, adapter: str = "c-master") -> tuple[bool, str]:
    p = Path(path_str).expanduser()
    if not p.exists():
        return False, f"le répertoire '{p}' n'existe pas."
    if not p.is_dir():
        return False, f"'{p}' existe mais n'est pas un répertoire."
    # Le maitre Make/ n'est plus attendu dans le workspace : il vit dans le package
    # (repo git Make, via YEMAYA_MAKE_HOME) et le scratch le copie a chaque build.
    return True, ""


## @brief Valide un nom de projet non vide et sans séparateur de chemin.
#  @param name Nom saisi.
#  @return Tuple (est_valide, message_erreur).
def _validate_project_name(name: str) -> tuple[bool, str]:
    cleaned = name.strip()
    if not cleaned:
        return False, "le nom du projet est obligatoire."
    if "/" in cleaned or "\\" in cleaned:
        return False, "le nom du projet ne doit pas contenir '/' ou '\\'."
    if cleaned in (".", "..", "Make"):
        return False, f"'{cleaned}' est un nom réservé."
    return True, ""


## @brief Déduit une valeur par défaut pour le répertoire workspace.
#  @return Chemin suggéré (existant de préférence).
def _guess_workspace() -> str:
    try:
        cfg = Cfg.load_global()
        ws_cfg = cfg.get("workspace")
        if ws_cfg and Path(ws_cfg).is_dir():
            return str(Path(ws_cfg))
    except Exception:
        pass

    cwd = Path.cwd()
    if (cwd / "Make" / "Makefile").is_file():
        return str(cwd)
    if (cwd.parent / "Make" / "Makefile").is_file():
        return str(cwd.parent)
    return str(cwd)


## @brief Déduit éventuellement un nom de projet si le dossier courant est un sous-dossier projet.
#  @param workspace_str Workspace sélectionné.
#  @return Nom de projet suggéré ou None si non déductible de façon sûre.
def _guess_project(workspace_str: str) -> str | None:
    cwd = Path.cwd().resolve()
    ws = Path(workspace_str).expanduser().resolve() if workspace_str else None
    if ws and cwd.parent == ws and cwd.name not in ("Make", ".git", ".svn"):
        if (
            (cwd / "src").is_dir()
            or (cwd / "AGENTS.md").is_file()
            or (cwd / "Makefile").is_file()
            or (cwd / "package.json").is_file()
            or (cwd / "pyproject.toml").is_file()
        ):
            return cwd.name
    return None


## @brief Construit le bloc Markdown d'onboarding technique pour AGENTS.md.
#  @param name Nom du projet.
#  @param adapter Passerelle de stack ("c-master", "c-make", "js-node", "js-npm", "python-stdlib").
#  @param vcs_name VCS configuré ("svn", "git", "none").
#  @param kind Type de cible principale pour c-master (fabrique).
#  @param target_name Nom de la cible pour c-master (fabrique).
#  @param src_files Liste des fichiers sources détectés.
#  @param manifest_files Liste des en-têtes/manifestes détectés.
#  @return Chaîne Markdown délimitée par MARKER_START et MARKER_END.
def _render_onboarding_block(
    name: str,
    adapter: str,
    vcs_name: str,
    kind: str,
    target_name: str,
    src_files: list[str],
    manifest_files: list[str],
) -> str:
    src_list = " ".join(src_files) if src_files else "(détection automatique par la passerelle)"
    man_list = " ".join(manifest_files) if manifest_files else "(aucun)"
    return (
        f"{MARKER_START}\n"
        f"## Environnement & Conventions Build (`{name}`)\n\n"
        f"- **Passerelle stack** : `{adapter}`\n"
        f"- **Gestion de versions (VCS)** : `{vcs_name}`\n"
        f"- **Type / cible** : `{kind}` (`{target_name}`)\n"
        f"- **Sources** : `{src_list}`\n"
        f"- **Headers / manifestes** : `{man_list}`\n\n"
        f"## Contrat de Test & Validation\n\n"
        f"- **Vérification locale** : `yemaya build-test --project {name}`\n"
        f"- **Boucle multi-agents** : `yemaya run --project {name}`\n"
        f"- **Garde-fous (`gates.py`)** : toute modification sur un fichier sensible ou protégé "
        f"requiert une validation humaine.\n"
        f"{MARKER_END}\n"
    )


## @brief Crée ou met à jour AGENTS.md tout en préservant les notes de l'utilisateur.
#  @param proj_dir Répertoire racine du projet.
#  @param name Nom du projet.
#  @param onboarding_block Bloc technique généré.
#  @param goal Objectif fonctionnel optionnel.
#  @return Statut textuel de l'opération.
def _upsert_agents_md(
    proj_dir: Path,
    name: str,
    onboarding_block: str,
    goal: str | None = None,
) -> str:
    agents_path = proj_dir / "AGENTS.md"
    goal_text = (
        goal.strip()
        if goal and goal.strip()
        else "Décrire ici la fonctionnalité à développer ou corriger, les invariants métier et les cas limites."
    )
    if not agents_path.exists():
        content = (
            f"# AGENTS.md — Projet `{name}`\n\n"
            f"## Objectif & Périmètre Fonctionnel\n\n"
            f"- {goal_text}\n\n"
            f"{onboarding_block}"
        )
        agents_path.write_text(content, encoding="utf-8")
        return "créé"

    existing = agents_path.read_text(encoding="utf-8")
    if goal and goal.strip() and goal.strip() not in existing:
        existing = existing.rstrip() + f"\n\n## Objectif Fonctionnel\n\n- {goal.strip()}\n"

    if MARKER_START in existing and MARKER_END in existing:
        before = existing.split(MARKER_START, 1)[0].rstrip()
        after = existing.split(MARKER_END, 1)[1].lstrip()
        updated = f"{before}\n\n{onboarding_block}" + (f"\n{after}" if after else "")
    else:
        updated = existing.rstrip() + "\n\n" + onboarding_block
    agents_path.write_text(updated, encoding="utf-8")
    return "mis à jour (section technique synchronisée)"


## @brief Exécute le wizard interactif pour les champs absents (ou tous si aucun argument).
#  @param args Namespace argparse courant.
#  @param explicit_fields Champs explicitement fournis en ligne de commande.
#  @return Namespace complété et validé.
def run_wizard(args: argparse.Namespace, explicit_fields: set[str]) -> argparse.Namespace:
    full_wizard = len(explicit_fields) == 0
    print("=== Assistant d'initialisation & onboarding de projet (yemaya init) ===")
    print("Appuyez sur ENTREE pour valider la valeur proposée entre [].\n")

    if full_wizard or "adapter" not in explicit_fields:
        from .adapters import available_adapters
        args.adapter = _ask_choice(
            "Passerelle de stack",
            available_adapters(),
            default=args.adapter,
        )

    if full_wizard or "vcs" not in explicit_fields:
        args.vcs = _ask_choice(
            "Système de gestion de versions (VCS)",
            ["svn", "git", "none"],
            default=args.vcs,
        )

    if "workspace" not in explicit_fields:
        default_ws = args.workspace or _guess_workspace()
        args.workspace = _ask_str(
            "Répertoire racine des projets",
            default=default_ws,
            required=True,
            validator=lambda p: _validate_workspace(p, args.adapter),
        )

    if "project" not in explicit_fields:
        default_proj = args.project or _guess_project(args.workspace)
        args.project = _ask_str(
            "Nom du projet",
            default=default_proj,
            required=True,
            validator=_validate_project_name,
        )

    args.adapter = normalize_adapter(args.adapter)
    if args.adapter == "c-make":
        if full_wizard or "kind" not in explicit_fields:
            args.kind = _ask_choice(
                "Type de cible principale",
                ["exe", "shared", "static"],
                default=args.kind,
            )

        if full_wizard or "with_header" not in explicit_fields:
            args.with_header = _ask_bool(
                "Générer un header initial dans src/ si src/ est vide",
                default=args.with_header,
            )

        if full_wizard or "deps" not in explicit_fields:
            args.deps = _ask_list(
                "Prérequis / dépendances de cible",
                default=args.deps,
            )

    if args.adapter in ("c-master", "c-make"):
        if full_wizard or "mode" not in explicit_fields:
            args.mode = _ask_choice(
                "Mode de build par défaut dans le .toml",
                ["debug", "nodebug"],
                default=args.mode,
            )

        if full_wizard or "bits" not in explicit_fields:
            args.bits = _ask_int(
                "Architecture cible (bits)",
                default=args.bits,
                choices=(32, 64),
            )

    if full_wizard or "goal" not in explicit_fields:
        args.goal = _ask_str(
            "Objectif fonctionnel initial pour AGENTS.md",
            default=args.goal or "",
            required=False,
        )

    if full_wizard or "max_retries" not in explicit_fields:
        args.max_retries = _ask_int(
            "Nombre maximum de retries par boucle",
            default=args.max_retries,
            min_val=0,
        )

    if full_wizard or "no_toml" not in explicit_fields:
        write_default = not args.no_toml
        args.no_toml = not _ask_bool(
            f"Générer le fichier projets/{args.project}.toml",
            default=write_default,
        )

    if full_wizard or "force" not in explicit_fields:
        args.force = _ask_bool(
            "Écraser Makefile et .toml s'ils existent déjà",
            default=args.force,
        )

    print()
    return args


## @brief Initialise ou adopte un projet dans l'espace de travail.
#  @param workspace Répertoire racine contenant les projets.
#  @param name Nom du projet.
#  @param adapter Passerelle de stack ("c-master", "c-make", "js-node", "js-npm", "python-stdlib").
#  @param vcs_name VCS ("svn", "git", "none").
#  @param kind Type de cible principale ("exe", "shared" ou "static") pour c-master (fabrique).
#  @param with_header Génère un header initial si src/ est vide (c-master).
#  @param deps Prérequis de cible ajoutés au Makefile projet (c-master).
#  @param goal Objectif fonctionnel optionnel pour AGENTS.md.
#  @param mode Mode de build ("debug" ou "nodebug").
#  @param bits Architecture cible (32 ou 64).
#  @param max_retries Nombre maximal de retries agents.
#  @param write_toml Génère projets/<name>.toml si True.
#  @param force Écrase Makefile et .toml existants si True.
#  @return Dictionnaire décrivant le mode, les actions effectuées et les prochaines étapes.
def init_project(
    workspace: Path,
    name: str,
    *,
    adapter: str = "c-master",
    vcs_name: str = "svn",
    kind: str = "exe",
    with_header: bool = False,
    deps: list[str] | None = None,
    goal: str | None = None,
    mode: str = "debug",
    bits: int = 64,
    max_retries: int = 2,
    write_toml: bool = True,
    force: bool = False,
) -> dict:
    adapter = normalize_adapter(adapter)
    ok_ws, err_ws = _validate_workspace(str(workspace), adapter)
    if not ok_ws:
        raise FileNotFoundError(f"Workspace invalide : {err_ws}")

    ok_proj, err_proj = _validate_project_name(name)
    if not ok_proj:
        raise ValueError(f"Nom de projet invalide : {err_proj}")

    ws_resolved = Path(workspace).expanduser().resolve()
    proj_dir = ws_resolved / name
    adopted = proj_dir.exists()
    actions: list[str] = []

    existing_srcs: list[str] = []
    existing_hdrs: list[str] = []
    test_files: list[str] = []
    target_name = name
    makefile_generated = False

    # Le maitre Make/ n'est PLUS installe dans le workspace : il vit dans le package
    # (repo git Make, source de verite unique) et le scratch le copie du
    # paquet a chaque build (voir scratch.new). Le workspace ne porte que les projets.
    if adapter == "c-master":
        for sub in ("src", "test", "test/src", "doc", "bin", "tmp", "debug/bin", "debug/tmp"):
            d = proj_dir / sub
            if not d.exists():
                d.mkdir(parents=True, exist_ok=True)
                actions.append(f"dossier créé : {sub}/")

        existing_srcs = sorted(p.name for p in (proj_dir / "src").glob("*.c"))
        existing_hdrs = sorted(p.name for p in (proj_dir / "src").glob("*.h"))

        src_name = f"{name}_ops.c" if kind in ("static", "shared") else "main.c"
        hdr_name = f"{name}_ops.h"

        if not existing_srcs:
            if with_header and not (proj_dir / "src" / hdr_name).exists():
                # __PUBLIC__ (declare.h) : exporte l'API de la lib sous MinGW/PE.
                # Le maitre genere include/<hdr> qui inclut declare.h avant ce contenu.
                (proj_dir / "src" / hdr_name).write_text(
                    f"#ifndef {name.upper()}_OPS_H\n"
                    f"#define {name.upper()}_OPS_H\n\n"
                    f"__PUBLIC__ int {name}_run(void);\n\n"
                    f"#endif\n",
                    encoding="utf-8",
                )
                existing_hdrs.append(hdr_name)
                actions.append(f"squelette créé : src/{hdr_name}")

            # Chevrons : le maitre compile avec -Iinclude -> le header public genere
            # (avec declare.h/__PUBLIC__) est trouve avant src/<hdr>.
            include_hdr = f'#include <{hdr_name}>\n' if with_header else ""
            body_fn = f"return {name}_run();" if with_header else "return 0;"
            helper_fn = f"int {name}_run(void) {{\n    return 0;\n}}\n\n" if with_header else ""
            (proj_dir / "src" / src_name).write_text(
                f"{include_hdr}{helper_fn}"
                f"#ifndef UNIT_TEST\nint main(void) {{\n    {body_fn}\n}}\n#endif\n",
                encoding="utf-8",
            )
            existing_srcs.append(src_name)
            actions.append(f"squelette créé : src/{src_name}")

        # Les sources de test vivent dans test/src/ (le maitre compile src/%.c relatif
        # au repertoire du Makefile de test, pattern Make/doc/test).
        test_src_dir = proj_dir / "test" / "src"
        test_files = sorted(p.name for p in test_src_dir.glob("*.c"))
        test_makefile_path = proj_dir / "test" / "Makefile"
        if not test_makefile_path.exists():
            test_src_name = f"test_{name}.c"
            # shared : le binaire de test lie la lib via TARGET_DEPS (prereq -> -L<dir> -l<name><bits>,
            # pattern Make/doc/test). exe/static : le test compile directement les sources du projet
            # (include relatif, UNIT_TEST). Le chemin du prereq suit le mode : debug/bin (debug)
            # ou bin (nodebug) — le maitre derive -L$(dir prereq) et -l<name><bits> de TARGET_DEPS.
            lib_subdir = "debug/bin" if mode == "debug" else "bin"
            # shared : le binaire de test LIE la lib (TARGET_DEPS -> -L<dir> -l<name><bits>)
            # et inclut le header public (TARGET_DEPS -> -I../include). exe/static : le test
            # compile directement les sources (UNIT_TEST, include relatif) — le maitre derive
            # -L$(dir prereq), -l<name><bits> et -I$(dir prereq) de TARGET_DEPS.
            if kind == "shared":
                test_prereqs = f"../{lib_subdir}/{name}.so ../include/{hdr_name}"
            else:
                test_prereqs = ""
            test_makefile_path.write_text(
                f"# ==============================================================================\n"
                f"# Makefile du module de test {name} (pattern Make/doc/test)\n"
                f"# ==============================================================================\n\n"
                f".PHONY: test clean{(' ' + test_prereqs) if test_prereqs else ''}\n\n"
                f"test:{(' ' + test_prereqs) if test_prereqs else ''}\n"
                f"\t$(MAKE_CMD) test_{name} \"SRC={test_src_name}\"\n\n"
                f"clean:\n"
                f"\t$(MAKE_CMD) clean\n",
                encoding="utf-8",
            )
            actions.append("Makefile de test généré : test/Makefile")
        if not test_files:
            first_src = existing_srcs[0]
            test_file = f"test_{name}.c"
            if kind == "shared":
                # Lie contre la lib : inclut le header public (<hdr> via -I../include), PAS le .c
                # (le .c utilise __PUBLIC__ + include <> qui ne resolvent que via la lib).
                (test_src_dir / test_file).write_text(
                    "#include <stdio.h>\n"
                    f"#include <{hdr_name}>\n\n"
                    "static int failures = 0;\n"
                    "static int total = 0;\n"
                    "static void check(int got, int want, const char *name) {\n"
                    "    total++;\n"
                    "    if (got == want) {\n"
                    f"        printf(\"{{\\\"suite\\\": \\\"{name}\\\", \\\"case\\\": \\\"%s\\\", \\\"status\\\": \\\"pass\\\", \\\"msg\\\": \\\"ok\\\", \\\"file\\\": \\\"test/src/{test_file}\\\", \\\"line\\\": %d}}\\n\", name, __LINE__);\n"
                    "    } else {\n"
                    "        failures++;\n"
                    f"        printf(\"{{\\\"suite\\\": \\\"{name}\\\", \\\"case\\\": \\\"%s\\\", \\\"status\\\": \\\"fail\\\", \\\"msg\\\": \\\"want %d got %d\\\", \\\"file\\\": \\\"test/src/{test_file}\\\", \\\"line\\\": %d}}\\n\", name, want, got, __LINE__);\n"
                    "    }\n"
                    "}\n\n"
                    "int main(void) {\n"
                    f"    check({name}_run(), 0, \"run\");\n"
                    f"    printf(\"{{\\\"suite\\\": \\\"__run__\\\", \\\"status\\\": \\\"pass\\\", \\\"total\\\": %d, \\\"passed\\\": %d, \\\"failed\\\": %d}}\\n\", total, total - failures, failures);\n"
                    "    return failures ? 1 : 0;\n"
                    "}\n",
                    encoding="utf-8",
                )
            else:
                # exe/static : UNIT_TEST (inclut le .c directement ; src/ -> ../../src/).
                (test_src_dir / test_file).write_text(
                    "#include <stdio.h>\n\n"
                    "#define UNIT_TEST\n"
                    f'#include "../../src/{first_src}"\n\n'
                    "int main(void) {\n"
                    f'    printf(\"{{\\\"suite\\\": \\\"{name}\\\", \\\"case\\\": \\\"smoke\\\", \\\"status\\\": \\\"pass\\\", \\\"msg\\\": \\\"ok\\\", \\\"file\\\": \\\"test/src/{test_file}\\\", \\\"line\\\": 10}}\\n\");\n'
                    f'    printf(\"{{\\\"suite\\\": \\\"__run__\\\", \\\"status\\\": \\\"pass\\\", \\\"total\\\": 1, \\\"passed\\\": 1, \\\"failed\\\": 0}}\\n\");\n'
                    "    return 0;\n"
                    "}\n",
                    encoding="utf-8",
                )
            test_files.append(test_file)
            actions.append(f"squelette créé : test/src/{test_file}")

        if kind == "exe":
            target_name = name
            extra_args = ""
        elif kind == "shared":
            target_name = f"{name}.so"
            # Pas de LDFLAGS par defaut : un squelette neuf n'a aucune dependance
            # externe. (-ldl est absent de MinGW/MSYS2 ; le test ifeq(OS,Windows_NT)
            # ne distingue pas MSYS2 de Linux.) L'utilisateur ajoute ce qu'il faut.
            extra_args = ""
        elif kind == "static":
            target_name = f"{name}.a"
            extra_args = ""
        else:
            raise ValueError(f"Type de cible non supporté : {kind}")

        makefile_path = proj_dir / "Makefile"
        makefile_generated = force or not makefile_path.exists()
        if makefile_generated:
            prereqs = " ".join(deps or [])
            prereq_part = f" {prereqs}" if prereqs else ""
            src_val = " ".join(existing_srcs)
            manifest_val = " ".join(existing_hdrs) if (with_header or existing_hdrs) else ""
            makefile_path.write_text(
                f"# ==============================================================================\n"
                f"# Makefile du module {name}\n"
                f"# ==============================================================================\n\n"
                f".PHONY: clean {target_name}\n\n"
                f"{target_name}:{prereq_part}\n"
                f'\t$(MAKE_CMD) {target_name} "SRC={src_val}" "MANIFEST={manifest_val}"{extra_args}\n\n'
                f"clean:\n"
                f"\t$(MAKE_CMD) clean\n",
                encoding="utf-8",
            )
            actions.append("Makefile généré")
        else:
            actions.append("Makefile existant conservé (utiliser --force pour régénérer)")
    elif adapter == "c-make":
        # Projet C generique : le projet porte son propre Makefile (pas de maitre Yemaya).
        # GCC + make suffisent ; la sortie est decidee par le Makefile du projet (bin/ ici).
        for sub in ("src", "test", "test/src"):
            d = proj_dir / sub
            if not d.exists():
                d.mkdir(parents=True, exist_ok=True)
                actions.append(f"dossier créé : {sub}/")

        existing_srcs = sorted(p.name for p in (proj_dir / "src").glob("*.c"))
        if not existing_srcs:
            src_name = "main.c"
            (proj_dir / "src" / src_name).write_text(
                f"int {name}_run(void) {{\n"
                f"    return 0;\n"
                f"}}\n\n"
                f"#ifndef UNIT_TEST\n"
                f"int main(void) {{\n"
                f"    return {name}_run();\n"
                f"}}\n"
                f"#endif\n",
                encoding="utf-8",
            )
            existing_srcs.append(src_name)
            actions.append(f"squelette créé : src/{src_name}")

        test_src_dir = proj_dir / "test" / "src"
        test_files = sorted(p.name for p in test_src_dir.glob("*.c"))
        test_makefile_path = proj_dir / "test" / "Makefile"
        if not test_makefile_path.exists():
            test_makefile_path.write_text(
                f"# Makefile de test de {name} (projet C generique : Makefile propre, pas de maitre)\n\n"
                f"CC ?= gcc\n"
                f"CFLAGS ?= -Wall -Wextra\n\n"
                f"test_{name}: src/test_{name}.c\n"
                f"\t$(CC) $(CFLAGS) -o $@ $<\n\n"
                f".PHONY: test clean\n"
                f"test: test_{name}\n\n"
                f"clean:\n"
                f"\trm -f test_{name}\n",
                encoding="utf-8",
            )
            actions.append("Makefile de test généré : test/Makefile")
        if not test_files:
            first_src = existing_srcs[0]
            test_file = f"test_{name}.c"
            (test_src_dir / test_file).write_text(
                "#include <stdio.h>\n\n"
                "#define UNIT_TEST\n"
                f'#include "../../src/{first_src}"\n\n'
                "int main(void) {\n"
                f'    printf("{{\\"suite\\": \\"{name}\\", \\"case\\": \\"smoke\\", \\"status\\": \\"pass\\", \\"msg\\": \\"ok\\", \\"file\\": \\"test/src/{test_file}\\", \\"line\\": 10}}\n");\n'
                f'    printf("{{\\"suite\\": \\"__run__\\", \\"status\\": \\"pass\\", \\"total\\": 1, \\"passed\\": 1, \\"failed\\": 0}}\n");\n'
                "    return 0;\n"
                "}\n",
                encoding="utf-8",
            )
            test_files.append(test_file)
            actions.append(f"squelette créé : test/src/{test_file}")

        target_name = name
        makefile_path = proj_dir / "Makefile"
        makefile_generated = force or not makefile_path.exists()
        if makefile_generated:
            src_val = " ".join(existing_srcs)
            makefile_path.write_text(
                f"# Makefile de {name} (projet C generique : son propre Makefile, pas de maitre Yemaya)\n\n"
                f"CC ?= gcc\n"
                f"CFLAGS ?= -Wall -Wextra\n\n"
                f".PHONY: {name} clean\n\n"
                f"{name}: {src_val}\n"
                f"\t@mkdir -p bin\n"
                f"\t$(CC) $(CFLAGS) -o bin/$@ $^\n\n"
                f"clean:\n"
                f"\trm -rf bin\n",
                encoding="utf-8",
            )
            actions.append("Makefile généré")
        else:
            actions.append("Makefile existant conservé (utiliser --force pour régénérer)")
    else:
        proj_dir.mkdir(parents=True, exist_ok=True)
        actions.append(f"projet préparé pour la passerelle '{adapter}'")

    onboarding_block = _render_onboarding_block(
        name, adapter, vcs_name, kind, target_name, existing_srcs, existing_hdrs
    )
    agents_status = _upsert_agents_md(proj_dir, name, onboarding_block, goal=goal)
    actions.append(f"AGENTS.md {agents_status}")

    if write_toml:
        projets_dir = Cfg.RAISON / "projets"
        projets_dir.mkdir(parents=True, exist_ok=True)
        toml_path = projets_dir / f"{name}.toml"
        if force or not toml_path.exists():
            lines = [
                f'name = "{name}"',
                f'path = "{name}"',
                f'adapter = "{adapter}"',
                f'vcs = "{vcs_name}"',
                "shared = false",
                "",
            ]
            if adapter == "c-master":
                suites_toml = ", ".join(f'"test/{t}"' for t in test_files)
                lines.extend([
                    "[build]",
                    f'mode = "{mode}"',
                    f"bits = {bits}",
                    f'steps = [["{name}", "{target_name}"], ["{name}/test", "test"]]',
                    f'test_binaries = ["test_{name}"]',
                    # Le maitre place le binaire dans <dir du Makefile>/<SUBDIR> :
                    # le Makefile de test est dans test/ -> test/debug/bin (debug) ou test/bin (nodebug).
                    f'test_bindir = "{name}/test/debug/bin"',
                    "",
                    "[test]",
                    f"suites = [{suites_toml}]",
                    "",
                ])
            elif adapter == "c-make":
                suites_toml = ", ".join(f'"test/{t}"' for t in test_files)
                lines.extend([
                    "[build]",
                    f'mode = "{mode}"',
                    f"bits = {bits}",
                    f'steps = [["{name}", "{name}"], ["{name}/test", "test"]]',
                    f'test_binaries = ["test_{name}"]',
                    # Le binaire de test est produit par le Makefile de test dans test/.
                    f'test_bindir = "{name}/test"',
                    "",
                    "[test]",
                    f"suites = [{suites_toml}]",
                    "",
                ])
            elif adapter == "js-npm":
                lines.extend([
                    "[node]",
                    'pkg_manager = "npm"',
                    "",
                ])
            elif adapter == "python-stdlib":
                lines.extend([
                    "[python]",
                    "# test_cmd = \"pytest -q\"",
                    "",
                ])
            lines.extend([
                "[agents]",
                f"max_retries = {max_retries}",
                "",
            ])
            toml_path.write_text("\n".join(lines), encoding="utf-8")
            actions.append(f"config générée : projets/{name}.toml")

    next = [
        f"Vérifier/compléter la section 'Objectif & Périmètre Fonctionnel' dans {proj_dir / 'AGENTS.md'}",
    ]
    if adapter in ("c-master", "c-make") and not makefile_generated:
        next.append(
            f"Aligner 'steps' du toml sur les cibles du Makefile existant de {name} "
            f"(la cible générée {target_name} n'y existe pas forcément, ex. shell puis test)"
        )
    next += [
        f"Lancer `yemaya check --project {name}` pour valider l'environnement, le VCS et le LLM",
        f"Lancer `yemaya build-test --project {name}` pour vérifier la baseline",
        f"Lancer `yemaya run --project {name}` pour démarrer la boucle multi-agents",
    ]

    return {
        "project": name,
        "path": str(proj_dir),
        "mode": "adoption" if adopted else "creation",
        "actions": actions,
        "next_steps": [f"{i}. {s}" for i, s in enumerate(next, start=1)],
    }


## @brief Détecte les options explicitement fournies en ligne de commande.
#  @param argv Liste d'arguments (défaut : sys.argv[1:]).
#  @return Ensemble des noms de champs explicités.
def _detect_explicit_fields(argv: list[str] | None = None) -> set[str]:
    tokens = sys.argv[1:] if argv is None else argv
    mapping = {
        "--adapter": "adapter",
        "--stack": "adapter",
        "--vcs": "vcs",
        "--workspace": "workspace",
        "--project": "project",
        "--kind": "kind",
        "--with-header": "with_header",
        "--no-header": "with_header",
        "--dep": "deps",
        "--goal": "goal",
        "--mode": "mode",
        "--bits": "bits",
        "--max-retries": "max_retries",
        "--no-toml": "no_toml",
        "--write-toml": "no_toml",
        "--force": "force",
        "--no-force": "force",
    }
    explicit: set[str] = set()
    for tok in tokens:
        name = tok.split("=", 1)[0]
        if name in mapping:
            explicit.add(mapping[name])
    return explicit


## @brief Construit le parseur CLI pour init.
#  @return Instance argparse.ArgumentParser.
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Initialise ou adopte un projet (CLI complète + wizard sur les champs manquants)"
    )
    parser.add_argument(
        "--adapter",
        "--stack",
        dest="adapter",
        choices=["c-master", "c-make", "python-stdlib", "js-node", "js-npm",
                 "c_make", "js_pure", "nodejs", "node-npm", "python"],
        default="c-master",
        help="Passerelle de stack (format <lang>-<driver> ; les noms legacy sont acceptés)",
    )
    parser.add_argument(
        "--vcs",
        dest="vcs",
        choices=["svn", "git", "none"],
        default="svn",
        help="Système de gestion de versions du projet",
    )
    parser.add_argument("--workspace", default="", help="Répertoire racine contenant les projets")
    parser.add_argument("--project", default="", help="Nom du projet à créer ou adopter")
    parser.add_argument("--kind", choices=["exe", "shared", "static"], default="exe", help="Type de cible (c-master)")
    parser.add_argument("--with-header", dest="with_header", action="store_true", default=False, help="Crée un header initial (c-master)")
    parser.add_argument("--no-header", dest="with_header", action="store_false", help="Ne crée pas de header initial")
    parser.add_argument("--dep", dest="deps", action="append", default=[], help="Prérequis de cible (répétable)")
    parser.add_argument("--goal", default="", help="Objectif fonctionnel à inscrire dans AGENTS.md")
    parser.add_argument("--mode", choices=["debug", "nodebug"], default="debug", help="Mode de build initial (c-master, c-make)")
    parser.add_argument("--bits", type=int, choices=[32, 64], default=64, help="Architecture cible 32 ou 64 (c-master, c-make)")
    parser.add_argument("--max-retries", type=int, default=2, help="Nombre max de retries agents")
    parser.add_argument("--no-toml", dest="no_toml", action="store_true", default=False, help="Ne génère pas projets/<nom>.toml")
    parser.add_argument("--write-toml", dest="no_toml", action="store_false", help="Génère projets/<nom>.toml")
    parser.add_argument("--force", dest="force", action="store_true", default=False, help="Écrase Makefile et .toml existants")
    parser.add_argument("--no-force", dest="force", action="store_false", help="Conserve Makefile et .toml existants")
    parser.add_argument(
        "--non-interactive",
        action="store_true",
        help="Ne lance jamais le wizard ; exige workspace et project et utilise les valeurs par défaut",
    )
    return parser


## @brief Point d'entrée principal de init_proj.py.
#  @param argv Arguments CLI optionnels.
#  @return Code de sortie (0 si succès).
def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    explicit_fields = _detect_explicit_fields(argv)

    if not args.non_interactive and (len(explicit_fields) == 0 or not args.workspace or not args.project):
        args = run_wizard(args, explicit_fields)

    if not args.workspace or not args.project:
        parser.error("Les options --workspace et --project sont requises en mode --non-interactive.")

    res = init_project(
        Path(args.workspace),
        args.project,
        adapter=args.adapter,
        vcs_name=args.vcs,
        kind=args.kind,
        with_header=args.with_header,
        deps=args.deps,
        goal=args.goal or None,
        mode=args.mode,
        bits=args.bits,
        max_retries=args.max_retries,
        write_toml=not args.no_toml,
        force=args.force,
    )
    print(f"Projet [{res['mode']}] : {res['path']}")
    for act in res["actions"]:
        print(f"  - {act}")
    print("Prochaines étapes :")
    for step in res["next_steps"]:
        print(f"  {step}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
