## @file orchestrator.py
#  @brief Orchestrateur principal du pipeline multi-agents (init / check / build-test / run).
#  @details Pilote les commandes d'environnement et la boucle orientée objectifs
#           (Review -> Coder -> Tester -> Gates -> Commit VCS). Expose toutes les
#           options en ligne de commande et bascule sur un wizard interactif pour
#           compléter les paramètres manquants (ou un wizard complet sans argument).
#  @author Romain Légault
#  @version 0.6.0
#  @copyright (c) Copyright Romain Légault. Tous droits réservés.

from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys
import tarfile

from . import builders
from . import config as Cfg
from . import gates
from . import i18n
from . import init_proj
from . import patch as patch_mod
from . import rapport
from . import scratch
from . import vcs
from .adapters import get_adapter
from .agents import coder, review, tester


## @brief Retourne et crée au besoin le répertoire de journaux d'exécution.
#  @return Chemin du dossier cycles/.
def _cycles_dir() -> Path:
    cycles_path = Cfg.RAISON / "cycles"
    cycles_path.mkdir(parents=True, exist_ok=True)
    return cycles_path


## @brief Retourne le chemin du fichier journal JSON d'un projet.
#  @param project_cfg Configuration du projet.
#  @return Chemin vers cycles/<projet>.json.
def _journal_path(project_cfg: dict) -> Path:
    return _cycles_dir() / (project_cfg["name"] + ".json")


## @brief Charge l'historique d'exécution d'un projet.
#  @param project_cfg Configuration du projet.
#  @return Liste des entrées enregistrées.
def _load_history(project_cfg: dict) -> list[dict]:
    journal_file = _journal_path(project_cfg)
    if not journal_file.exists():
        return []
    return json.loads(journal_file.read_text(encoding="utf-8"))


## @brief Ajoute une entrée au journal JSON d'un projet.
#  @param project_cfg Configuration du projet.
#  @param entry Dictionnaire représentant l'événement à journaliser.
def _append_journal(project_cfg: dict, entry: dict) -> None:
    history = _load_history(project_cfg)
    history.append(entry)
    _journal_path(project_cfg).write_text(
        json.dumps(history, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


## @brief Liste les noms de projets configurés dans projets/*.toml.
#  @return Liste triée des noms de projets disponibles.
def _list_configured_projects() -> list[str]:
    projects_dir = Cfg.RAISON / "projets"
    if not projects_dir.is_dir():
        return []
    return sorted(toml_file.stem for toml_file in projects_dir.glob("*.toml"))


## @brief Déduit le nom du projet courant si le répertoire de travail correspond à un projet connu.
#  @return Nom du projet déduit ou None si ambigu/inconnu.
def _guess_project() -> str | None:
    projects = _list_configured_projects()
    cwd = Path.cwd().resolve()
    if cwd.name in projects:
        return cwd.name
    if len(projects) == 1:
        return projects[0]
    return None


## @brief Transfère le répertoire scratch local vers l'hôte Linux via tar over SSH.
#  @param global_cfg Configuration globale.
#  @param scratch_root Racine locale du scratch à transférer.
def _transfer_scratch(global_cfg: dict, scratch_root: Path) -> None:
    remote = global_cfg["remote"]
    cmd = (
        "rm -rf %s && mkdir -p %s && tar -xf - -C %s"
        % (remote["scratch"], remote["scratch"], remote["scratch"])
    )
    proc = subprocess.Popen(
        ["ssh", "-o", "StrictHostKeyChecking=accept-new", remote["host"], cmd],
        stdin=subprocess.PIPE,
    )
    assert proc.stdin is not None
    with tarfile.open(fileobj=proc.stdin, mode="w") as archive:
        archive.add(str(scratch_root), arcname=".")
    proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError("scratch transfer failed (rc=%d)" % rc)


## @brief Compile et exécute les tests sur un environnement scratch donné.
#  @param global_cfg Configuration globale.
#  @param project_cfg Configuration du projet.
#  @param scratch_env Instance de scratch isolé.
#  @return Tuple (log, results, is_green_flag, details, summary, fails).
def _build_and_test(
    global_cfg: dict,
    project_cfg: dict,
    scratch_env,
) -> tuple[str, list[dict], bool, list[dict], dict, list[dict]]:
    if global_cfg["build_on"] == "linux":
        _transfer_scratch(global_cfg, scratch_env.root)
    return builders.run_tests(global_cfg, project_cfg, scratch_env)


## @brief Charge le contenu du fichier AGENTS.md du projet s'il existe.
#  @param global_cfg Configuration globale.
#  @param project_cfg Configuration du projet.
#  @return Contenu texte de AGENTS.md ou chaîne vide.
def _load_agents_md(global_cfg: dict, project_cfg: dict) -> str:
    agents_path = Path(global_cfg["workspace"]) / project_cfg["path"] / "AGENTS.md"
    if agents_path.is_file():
        return agents_path.read_text(encoding="utf-8", errors="replace")
    return ""


## @brief Rassemble les fichiers pertinents via la passerelle de stack du projet.
#  @param global_cfg Configuration globale.
#  @param project_cfg Configuration du projet.
#  @param suites Liste des fichiers de test configurés (conservée pour compatibilité).
#  @param issue Constat optionnel ciblé en priorité.
#  @param scope_files Liste optionnelle de fichiers restreignant le périmètre.
#  @return Dictionnaire {chemin_relatif: contenu}.
def _collect_files(
    global_cfg: dict,
    project_cfg: dict,
    suites: list[str],
    issue: dict | None = None,
    scope_files: list[str] | None = None,
) -> dict[str, str]:
    _ = suites
    adapter = get_adapter(project_cfg)
    return adapter.collect_context(
        project_cfg,
        Path(global_cfg["workspace"]),
        issue=issue,
        scope_files=scope_files,
    )


## @brief Vérifie l'état de l'environnement (workspace, projet, stack, VCS, LLM, SSH).
#  @param global_cfg Configuration globale.
#  @param project_cfg Configuration du projet.
#  @return Code de sortie (0 si vérification exécutée).
def cmd_check(global_cfg: dict, project_cfg: dict) -> int:
    ws = Path(global_cfg["workspace"])
    print("workspace :", ws, "OK" if ws.is_dir() else "MANQUANT")
    proj = ws / project_cfg["path"]
    print("projet    :", proj, "OK" if proj.is_dir() else "MANQUANT")
    print("AGENTS.md :", "OK" if (proj / "AGENTS.md").exists() else "ABSENT")

    adapter = get_adapter(project_cfg)
    env_info = adapter.prepare_env(project_cfg, ws)
    print("passerelle:", adapter.adapter_name, "—", "OK" if env_info.get("ready") else "A VERIFIER")
    make_dir = str(env_info.get("make_dir") or "")
    if make_dir:
        print("maitre    :", make_dir, "OK")

    vcs_adapter = vcs.get_vcs(project_cfg)
    print("vcs       :", vcs_adapter.vcs_name)

    from . import llm
    llm_cfg = global_cfg["llm"]
    # Pas de [llm] configure (base_url par defaut + pas de cle) : on ne tente pas de
    # connexion (qui echouerait sur le defaut Ollama) — message clair a la place.
    if not llm_cfg.get("key") and llm_cfg.get("base_url") == "http://127.0.0.1:11434/v1":
        print("llm       : NON CONFIGURE — ajoute [llm] dans config.toml (voir README)")
    else:
        try:
            client = llm.LLM(
                llm_cfg["base_url"],
                llm_cfg.get("model"),
                llm_cfg.get("key"),
                timeout=llm_cfg.get("timeout", 300),
            )
            print("llm       : OK — modele servi =", client.model)
        except Exception as exc:
            print("llm       : ECHOUE :", exc)

    if global_cfg["build_on"] == "linux":
        res = subprocess.run(
            [
                "ssh",
                "-o",
                "BatchMode=yes",
                "-o",
                "ConnectTimeout=5",
                global_cfg["remote"]["host"],
                "mkdir -p %s && echo OK" % global_cfg["remote"]["scratch"],
            ],
            capture_output=True,
            text=True,
        )
        print(
            "ssh       :",
            "OK" if res.returncode == 0 else "ECHOUE — " + (res.stderr.strip() or "cles ssh a verifier"),
        )
    return 0


## @brief Exécute uniquement la compilation et les tests de référence dans un scratch.
#  @param global_cfg Configuration globale.
#  @param project_cfg Configuration du projet.
#  @return 0 si vert, 1 si rouge.
def cmd_build_test(global_cfg: dict, project_cfg: dict) -> int:
    scratch_env = scratch.new(global_cfg, project_cfg)
    try:
        log, results, green, details, summary, fails = _build_and_test(global_cfg, project_cfg, scratch_env)
    finally:
        scratch_env.dispose()
    print(log)
    print("=" * 70)
    print(
        json.dumps(
            {"results": results, "summary": summary, "failures": fails},
            ensure_ascii=False,
            indent=2,
        )
    )
    print(f"{i18n.t('resultat')} :", i18n.t("green") if green else i18n.t("red"))
    return 0 if green else 1


## @brief Évalue si l'objectif défini pour le run est atteint.
#  @param goal Dictionnaire d'objectif (type, feature, severities).
#  @param issues Liste des constats remontés par l'agent de revue.
#  @param green True si les tests sont au vert sans nouveau warning.
#  @return Tuple (reached: bool, blocking_issues: list[dict], reason: str).
def _evaluate_goal(goal: dict, issues: list[dict], green: bool) -> tuple[bool, list[dict], str]:
    severities = set(goal.get("severities", ["critical"]))
    blocking = [
        item for item in issues
        if item.get("severity") in severities and item.get("fact")
    ]
    goal_type = goal.get("type", "zero_critical_bugs")

    if goal_type == "zero_critical_bugs":
        if not blocking and green:
            return True, [], "objectif atteint : aucun bug bloquant et tests au vert."
        return False, blocking, f"{len(blocking)} constat(s) bloquant(s) restant(s)"

    if goal_type == "feature_verified":
        if not blocking and green:
            return True, [], f"objectif atteint : fonctionnalité '{goal.get('feature', '')}' validée et testée."
        return False, blocking, f"fonctionnalité non validée ({len(blocking)} constat(s), green={green})"

    return False, blocking, "type d'objectif inconnu"


## @brief Exécute la boucle multi-agents orientée objectifs (Review -> Coder -> Tester).
#  @param global_cfg Configuration globale.
#  @param project_cfg Configuration du projet.
#  @param max_it Nombre maximal d'itérations de la boucle principale.
#  @param goal Dictionnaire décrivant l'objectif du run.
#  @param dry_run Si True, valide dans scratch sans effectuer de commit VCS.
#  @param auto_approve Si True, valide automatiquement les gates non bloquants.
#  @return Code de sortie (0 si terminé proprement).
def cmd_run(
    global_cfg: dict,
    project_cfg: dict,
    max_it: int,
    goal: dict,
    *,
    dry_run: bool = False,
    auto_approve: bool = False,
) -> int:
    suites = project_cfg.get("test", {}).get("suites", [])
    agents_md = _load_agents_md(global_cfg, project_cfg)
    history = _load_history(project_cfg)
    handled_facts = {
        entry["issue"]["fact"]
        for entry in history
        if entry.get("green") and isinstance(entry.get("issue"), dict) and entry["issue"].get("fact")
    }

    print(
        f"=== Démarrage run [{project_cfg['name']}] | objectif={goal['type']} | dry_run={dry_run} ==="
    )
    for iteration in range(1, max_it + 1):
        scratch_env = scratch.new(global_cfg, project_cfg)
        try:
            log, results, green, details, summary, fails = _build_and_test(
                global_cfg, project_cfg, scratch_env
            )
            warns = rapport.parse_warnings(log)
        finally:
            scratch_env.dispose()

        print(
            "[it%d] baseline : %s | %d echec(s) | %d warning(s)"
            % (iteration, "vert" if green else "rouge", len(fails), len(warns))
        )

        review_files = _collect_files(
            global_cfg, project_cfg, suites, scope_files=goal.get("files")
        )
        issues = review.review(
            global_cfg,
            project_cfg,
            files=review_files,
            fails=fails,
            warns=warns,
            goal=goal,
            handled_facts=handled_facts,
            agents_md=agents_md,
        )

        reached, blocking, status_reason = _evaluate_goal(goal, issues, green)
        if reached:
            print("STOP :", status_reason)
            _append_journal(
                project_cfg,
                {
                    "iteration": iteration,
                    "goal": goal,
                    "stop_reason": status_reason,
                    "green": green,
                    "fails_count": len(fails),
                    "warns_count": len(warns),
                },
            )
            break

        if not blocking:
            print("STOP : tests encore rouges mais aucun constat actionnable retourné par la revue.")
            _append_journal(
                project_cfg,
                {
                    "iteration": iteration,
                    "goal": goal,
                    "stop_reason": "no_actionable_issue",
                    "green": green,
                },
            )
            break

        issue = blocking[0]
        if issue["fact"] in handled_facts:
            _append_journal(
                project_cfg,
                {
                    "iteration": iteration,
                    "goal": goal,
                    "issue": issue,
                    "stop_reason": "convergence",
                },
            )
            print("STOP : convergence — %s déjà traité et réapparaît." % issue["fact"])
            break

        print(
            "[it%d] cible [%s] : %s %s:%s — %s"
            % (
                iteration,
                issue.get("severity", "?"),
                issue.get("id", "?"),
                issue.get("file", ""),
                issue.get("line", ""),
                issue.get("title", ""),
            )
        )

        cycle_green = False
        feedback = None
        for attempt in range(project_cfg["agents"]["max_retries"] + 1):
            coder_files = _collect_files(
                global_cfg,
                project_cfg,
                suites,
                issue=issue,
                scope_files=goal.get("files"),
            )
            patch_out = coder.fix(
                global_cfg,
                issue,
                coder_files,
                feedback,
                agents_md=agents_md,
            )
            if patch_out.strip().startswith("GATE:"):
                print("GATE :", patch_out.strip())
                _append_journal(
                    project_cfg,
                    {
                        "iteration": iteration,
                        "attempt": attempt + 1,
                        "goal": goal,
                        "issue": issue,
                        "gate": patch_out.strip(),
                    },
                )
                break

            gate_reasons = gates.classer(
                patch_mod.touches(patch_out),
                patch_out,
                shared=bool(project_cfg.get("shared")),
            )
            if gate_reasons:
                print("--- GATE HUMAIN ---")
                for reason in gate_reasons:
                    print("  *", reason)
                print(patch_out)
                if not auto_approve:
                    if input("appliquer + valider ? [o/N] ").strip().lower() != "o":
                        _append_journal(
                            project_cfg,
                            {
                                "iteration": iteration,
                                "attempt": attempt + 1,
                                "goal": goal,
                                "issue": issue,
                                "gate": gate_reasons,
                                "rejected": True,
                            },
                        )
                        print("patch refusé, arrêt.")
                        break

            trial_scratch = scratch.new(global_cfg, project_cfg)
            attempt_green = False
            try:
                try:
                    patch_mod.apply(trial_scratch.proj, patch_out)
                except patch_mod.PatchError as err:
                    print("  patch inapplicable :", err)
                    feedback = (
                        "your patch could not be applied (%s). "
                        "Make sure context lines match the target file EXACTLY."
                    ) % err
                else:
                    test_report = tester.run_tests(
                        global_cfg,
                        project_cfg,
                        trial_scratch,
                        issue=issue,
                        baseline_warns=warns,
                        runner=_build_and_test,
                    )
                    test_ok = test_report["green"]
                    attempt_fails = test_report["fails"]
                    new_warns = test_report["new_warns"]

                    if test_ok:
                        if not dry_run:
                            commit_msg = (
                                "fix(%s): %s [agent it%d]"
                                % (project_cfg["name"], issue.get("title", ""), iteration)
                            )
                            vcs.apply_and_commit(global_cfg, project_cfg, patch_out, commit_msg)
                        handled_facts.add(issue["fact"])
                        _append_journal(
                            project_cfg,
                            {
                                "iteration": iteration,
                                "attempt": attempt + 1,
                                "goal": goal,
                                "issue": issue,
                                "green": True,
                                "dry_run": dry_run,
                                "patch": patch_out,
                                "new_warnings": new_warns,
                            },
                        )
                        print(
                            "  VERT — %s (%s)."
                            % (
                                "dry-run validé sans commit" if dry_run else "commit effectué",
                                issue.get("id", "?"),
                            )
                        )
                        cycle_green = True
                        attempt_green = True
                    else:
                        print(
                            "  ROUGE (essai %d) : %d echec(s), %d warning(s) neuf(s)."
                            % (attempt + 1, len(attempt_fails), len(new_warns))
                        )
                        feedback = "targeted or regression tests failed.\n"
                        if attempt_fails:
                            feedback += "Failures:\n" + "\n".join(
                                "  [%s/%s] %s @ %s:%s"
                                % (
                                    fail.get("suite"),
                                    fail.get("case"),
                                    fail.get("msg", ""),
                                    fail.get("file", ""),
                                    fail.get("line", ""),
                                )
                                for fail in attempt_fails
                            )
                        if new_warns:
                            feedback += "\nNew warnings:\n" + "\n".join(
                                "  %s:%s %s" % (warn["file"], warn["line"], warn["msg"])
                                for warn in new_warns
                            )
            finally:
                trial_scratch.dispose()

            if attempt_green:
                break

        if not cycle_green:
            _append_journal(
                project_cfg,
                {
                    "iteration": iteration,
                    "goal": goal,
                    "issue": issue,
                    "stop_reason": "persistent_red_or_gate",
                },
            )
            print(
                "STOP sur l'issue %s (rouge persistant ou gate). Escalade manuelle."
                % issue.get("id", "?")
            )
            break

    print("fin de run.")
    return 0


## @brief Valide qu'un projet possède bien un fichier de configuration projets/<nom>.toml.
#  @param name Nom du projet saisi.
#  @return Tuple (is_valid, error_message).
def _validate_configured_project(name: str) -> tuple[bool, str]:
    cleaned = name.strip()
    if not cleaned:
        return False, "le nom du projet est obligatoire."
    toml_path = Cfg.RAISON / "projets" / f"{cleaned}.toml"
    if not toml_path.is_file():
        available = _list_configured_projects()
        hint = (
            f" Projets configurés : {', '.join(available)}."
            if available
            else " Lancez d'abord `yemaya init`."
        )
        return False, f"configuration introuvable ({toml_path}).{hint}"
    return True, ""


## @brief Exécute le wizard interactif de l'orchestrateur pour compléter les options manquantes.
#  @param args Namespace argparse initial.
#  @param explicit_fields Ensemble des noms d'options explicitement passées sur la CLI.
#  @return Namespace complété.
def run_wizard(args: argparse.Namespace, explicit_fields: set[str]) -> argparse.Namespace:
    full_wizard = len(explicit_fields) == 0
    print("=== Assistant d'orchestration (yemaya) ===")
    print("Appuyez sur ENTREE pour valider la valeur proposée entre [].\n")

    if "cmd" not in explicit_fields or not args.cmd:
        args.cmd = init_proj._ask_choice(
            "Action à exécuter",
            ["run", "build-test", "check", "init"],
            default=args.cmd or "run",
        )

    if args.cmd == "init":
        return args

    if "project" not in explicit_fields or not args.project:
        available = _list_configured_projects()
        if available:
            print(f"Projets configurés disponibles : {', '.join(available)}")
        args.project = init_proj._ask_str(
            "Nom du projet",
            default=args.project or _guess_project(),
            required=True,
            validator=_validate_configured_project,
        )

    if args.cmd == "run":
        if full_wizard or "goal_type" not in explicit_fields:
            args.goal_type = init_proj._ask_choice(
                "Type d'objectif",
                ["zero_critical_bugs", "feature_verified"],
                default=args.goal_type,
            )

        if args.goal_type == "feature_verified" and (
            full_wizard or "feature" not in explicit_fields
        ):
            args.feature = init_proj._ask_str(
                "Nom ou description de la fonctionnalité à vérifier",
                default=args.feature or None,
                required=True,
            )

        if full_wizard or "severities" not in explicit_fields:
            args.severities = init_proj._ask_list(
                "Sévérités bloquantes (ex: critical, major)",
                default=args.severities or ["critical"],
            )

        if full_wizard or "files" not in explicit_fields:
            args.files = init_proj._ask_list(
                "Restreindre le périmètre à certains fichiers (vide = tout le projet)",
                default=args.files,
            )

        if full_wizard or "max_it" not in explicit_fields:
            args.max_it = init_proj._ask_int(
                "Nombre maximal d'itérations",
                default=args.max_it,
                min_val=1,
            )

        if full_wizard or "dry_run" not in explicit_fields:
            args.dry_run = init_proj._ask_bool(
                "Mode dry-run (tester dans scratch sans commit VCS)",
                default=args.dry_run,
            )

    print()
    return args


## @brief Détecte quelles options CLI ont été explicitement fournies par l'utilisateur.
#  @param argv Liste d'arguments CLI (défaut : sys.argv[1:]).
#  @return Ensemble des champs explicités.
def _detect_explicit_fields(argv: list[str] | None = None) -> set[str]:
    tokens = sys.argv[1:] if argv is None else argv
    mapping = {
        "--project": "project",
        "--max-it": "max_it",
        "--goal-type": "goal_type",
        "--feature": "feature",
        "--severity": "severities",
        "--file": "files",
        "--dry-run": "dry_run",
        "--no-dry-run": "dry_run",
        "--auto-approve": "auto_approve",
    }
    explicit: set[str] = set()
    for idx, tok in enumerate(tokens):
        if idx == 0 and not tok.startswith("-"):
            explicit.add("cmd")
            continue
        arg_name = tok.split("=", 1)[0]
        if arg_name in mapping:
            explicit.add(mapping[arg_name])
    return explicit


## @brief Construit le parseur CLI principal de l'orchestrateur.
#  @return Instance argparse.ArgumentParser configurée.
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="yemaya",
        description="Pipeline multi-agents orienté objectifs (init / check / build-test / run)",
    )
    parser.add_argument(
        "cmd",
        nargs="?",
        choices=["init", "check", "build-test", "run"],
        default="",
        help="Commande à exécuter (omis = wizard complet)",
    )
    parser.add_argument("--project", default="", help="Nom du projet (projets/<nom>.toml)")
    parser.add_argument("--max-it", type=int, default=5, help="Nombre maximal d'itérations pour run")
    parser.add_argument(
        "--goal-type",
        choices=["zero_critical_bugs", "feature_verified"],
        default="zero_critical_bugs",
        help="Objectif du run",
    )
    parser.add_argument(
        "--feature",
        default="",
        help="Fonctionnalité visée (si goal-type=feature_verified)",
    )
    parser.add_argument(
        "--severity",
        dest="severities",
        action="append",
        default=[],
        help="Sévérité bloquante (répétable, défaut: critical)",
    )
    parser.add_argument(
        "--file",
        dest="files",
        action="append",
        default=[],
        help="Fichier inclus dans le périmètre d'analyse (répétable)",
    )
    parser.add_argument(
        "--dry-run",
        dest="dry_run",
        action="store_true",
        default=False,
        help="Ne fait pas de commit VCS",
    )
    parser.add_argument(
        "--no-dry-run",
        dest="dry_run",
        action="store_false",
        help="Autorise le commit VCS si vert",
    )
    parser.add_argument(
        "--auto-approve",
        action="store_true",
        default=False,
        help="Valide automatiquement les gates",
    )
    parser.add_argument(
        "--non-interactive",
        action="store_true",
        help="Désactive le wizard ; exige tous les paramètres obligatoires sur la CLI",
    )
    return parser


## @brief Point d'entrée principal de l'orchestrateur.
#  @param argv Arguments CLI optionnels (hors sous-commande init déléguée).
#  @return Code de sortie du processus.
def main(argv: list[str] | None = None) -> int:
    raw_argv = sys.argv[1:] if argv is None else argv

    if raw_argv and raw_argv[0] == "init":
        return init_proj.main(raw_argv[1:])

    parser = build_parser()
    args = parser.parse_args(raw_argv)
    explicit_fields = _detect_explicit_fields(raw_argv)

    if not args.non_interactive and (len(explicit_fields) == 0 or not args.cmd or not args.project):
        args = run_wizard(args, explicit_fields)

    if args.cmd == "init":
        return init_proj.main([])

    if not args.cmd or not args.project:
        parser.error("La commande et --project sont requis en mode --non-interactive.")

    ok_proj, err_proj = _validate_configured_project(args.project)
    if not ok_proj:
        parser.error(err_proj)

    global_cfg = Cfg.load_global()
    project_cfg = Cfg.load_project(args.project)

    if args.cmd == "check":
        return cmd_check(global_cfg, project_cfg)
    if args.cmd == "build-test":
        return cmd_build_test(global_cfg, project_cfg)

    if args.goal_type == "feature_verified" and not args.feature:
        parser.error("L'option --feature est requise lorsque --goal-type=feature_verified.")

    goal = {
        "type": args.goal_type,
        "feature": args.feature,
        "severities": args.severities or ["critical"],
        "files": args.files,
    }
    return cmd_run(
        global_cfg,
        project_cfg,
        args.max_it,
        goal,
        dry_run=args.dry_run,
        auto_approve=args.auto_approve,
    )


if __name__ == "__main__":
    raise SystemExit(main())
