## @file c_master.py
#  @brief Passerelle C/C++ pour la fabrique Yemaya : maitre Make/ (Makefile + setup) et Makefiles projet.
#  @details Gère REGISTER_SIZE, DEBUG, les cibles/étapes configurées, la collecte des fichiers
#           sources/en-têtes/tests ainsi que l'exécution de la compilation et des tests.
#  @author Romain Légault
#  @version 0.1.0
#  @copyright (c) Copyright Romain Légault. Tous droits réservés.

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
from typing import Any

import yemaya_make

from .base import StackAdapter


## @class CMasterAdapter
#  @brief Adaptateur de build et de test pour la fabrique Yemaya (C/C++ + maitre Make/).
class CMasterAdapter(StackAdapter):
    ## @var adapter_name
    #  @brief Nom de la passerelle C/C++ (format <lang>-<driver>).
    adapter_name: str = "c-master"

    ## @brief Construit les variables d'environnement dérivées de la configuration projet.
    #  @param project_cfg Configuration du projet.
    #  @return Dictionnaire des variables d'environnement à injecter.
    def _build_env(self, project_cfg: dict) -> dict[str, str]:
        env = dict(os.environ)
        build_cfg = project_cfg.get("build", {})
        bits = str(build_cfg.get("bits", 64))
        mode = build_cfg.get("mode", "debug")
        env["REGISTER_SIZE"] = bits
        if mode == "debug":
            env["DEBUG"] = "yes"
        elif mode == "nodebug":
            env["DEBUG"] = "no"
        # windows/POSIX (MSYS2) : make/gcc/gawk/md5sum ne sont pas sur le PATH Windows.
        # On detecte le prefix MSYS2 et on prepend ses dirs (forme Windows ; le bash
        # MSYS les traduit en POSIX pour le shell enfant). No-op sous Linux natif.
        tool_dirs = self._msys2_tool_dirs()
        if tool_dirs:
            env["PATH"] = os.pathsep.join(tool_dirs) + os.pathsep + env.get("PATH", "")
        return env

    ## @brief Résout le répertoire du projet à l'intérieur de workdir.
    #  @param project_cfg Configuration du projet.
    #  @param workdir Répertoire racine (workspace ou scratch).
    #  @return Chemin du répertoire projet.
    def _project_dir(self, project_cfg: dict, workdir: Path) -> Path:
        rel = project_cfg.get("path", project_cfg.get("name", ""))
        candidate = workdir / rel if rel else workdir
        return candidate if candidate.exists() else workdir

    ## @brief Affiche une ligne d'observabilité préfixée [yemaya] (flush pour ne pas bloquer).
    #  @param message Message à afficher.
    @staticmethod
    def _trace(message: str) -> None:
        print(f"[yemaya] {message}", flush=True)

    ## @brief Express un chemin en relatif de la racine workdir (lisible dans les traces).
    #  @param cwd Chemin absolu.
    #  @param root Racine de référence.
    #  @return Chemin relatif (ou absolu si hors racine).
    @staticmethod
    def _relpath(cwd: Path, root: Path) -> str:
        try:
            return str(cwd.relative_to(root)) or "."
        except ValueError:
            return str(cwd)

    ## @brief Résout le couple (répertoire de travail, cible make) d'une étape de build.
    #  @param project_cfg Configuration du projet.
    #  @param root Racine du workspace ou du scratch.
    #  @param step Étape : soit "cible", soit [dir, cible] (dir relatif à la racine).
    #  @return Tuple (répertoire absolu, cible make).
    def _step_dir_and_target(self, project_cfg: dict, root: Path, step: Any) -> tuple[Path, str]:
        if isinstance(step, (list, tuple)):
            parts = [str(part).strip() for part in step if str(part).strip()]
            if not parts:
                raise ValueError(f"étape de build vide : {step!r}")
            target = parts[-1]
            rel_dir = "/".join(parts[:-1]) if len(parts) > 1 else ""
        else:
            target = str(step)
            rel_dir = ""
        cwd = root / rel_dir if rel_dir else self._project_dir(project_cfg, root)
        return cwd, target

    ## @brief Convertit un chemin en forme POSIX exploitable par bash (no-op sous Linux).
    #  @details Sous Windows (ou en session Git Bash locale), `U:\Projects\...` est illisible
    #           par bash ; la forme drive-letter `U:/...` devient `/u/...` (convention MSYS).
    #  @param p Chemin à convertir.
    #  @return Représentation POSIX du chemin.
    ## @brief Detecte la racine MSYS2 (C:\msys64, C:\msys32, ...).
    #  @details Necessaire pour choisir un runtime bash+make COHERENT sous windows/POSIX :
    #           un bash d'un runtime MSYS (Git Bash) ne propage ni les variables d'env ni
    #           les chemins /tmp a un make d'un autre runtime (MSYS2). Sous Linux natif,
    #           aucun MSYS2 : retourne None.
    @staticmethod
    def _msys2_root() -> Path | None:
        if os.name != "nt" and not os.environ.get("MSYSTEM"):
            return None
        roots: list[str] = []
        prefix = os.environ.get("MSYSTEM_PREFIX")
        if prefix:
            roots.append(prefix)
        for drive in ("C", "D"):
            for name in ("msys64", "msys32"):
                roots.append(f"{drive}:\\" + name)
        for root in roots:
            root_p = Path(root)
            if (root_p / "usr" / "bin" / "make.exe").is_file():
                return root_p
        return None

    ## @brief Detecte les repertoires d'outils MSYS2 (make, gcc, gawk, md5sum).
    #  @details Sous windows/POSIX, le PATH Windows n'inclut pas MSYS2 ; le build
    #           bash a besoin de make/gcc/gawk/md5sum. Retourne les chemins en forme
    #           Windows (le bash MSYS2 les traduit en POSIX). Vide sous Linux natif.
    @classmethod
    def _msys2_tool_dirs(cls) -> list[str]:
        root = cls._msys2_root()
        if root is None:
            return []
        dirs = [str(root / "usr" / "bin")]
        mingw = root / "mingw64" / "bin"
        if (mingw / "gcc.exe").is_file():
            dirs.insert(0, str(mingw))
        return dirs

    ## @brief Retourne le shell a utiliser pour les builds POSIX.
    #  @details Sous windows/POSIX avec MSYS2 detecte, utilise le bash MSYS2 (runtime
    #           coherent avec make/gcc MSYS2 : variables d'env + chemins /tmp traduits).
    #           Sinon le bash du PATH (Linux, WSL, Git Bash). None si aucun bash.
    @classmethod
    def _posix_shell(cls) -> str | None:
        root = cls._msys2_root()
        if root is not None:
            bash = root / "usr" / "bin" / "bash.exe"
            if bash.is_file():
                return str(bash)
        return shutil.which("bash")

    @staticmethod
    def _posix_path(p: Path) -> str:
        s = str(p)
        m = re.fullmatch(r"([A-Za-z]):[\\/](.*)", s)
        if m:
            return "/" + m.group(1).lower() + "/" + m.group(2).replace("\\", "/")
        # défensif : aucun backslash ne doit survivre dans une commande bash.
        return s.replace("\\", "/")

    ## @brief Construit la commande bash d'une étape de build sous POSIX.
    #  @details Chaque étape s'exécute dans sa session shell : les variables de Make/setup
    #           (MAKE = make -f <maitre> "TARGET_DEPS=$^", DEBUG, REGISTER_SIZE, PATH,
    #           LD_LIBRARY_PATH) sont des variables de session et ne vivent que dans ce shell.
    #           La source de setup se fait depuis la racine (elle itère les répertoires du
    #           premier niveau pour PATH/LD_LIBRARY_PATH).
    #  @param root Racine du workspace ou du scratch.
    #  @param project_cfg Configuration du projet.
    #  @param cwd Répertoire de travail de l'étape.
    #  @param target Cible make de l'étape (vide = cible par défaut).
    #  @return Chaîne de commande bash complète.
    def _posix_step_cmd(self, root: Path, project_cfg: dict, cwd: Path, target: str) -> str:
        mode = project_cfg.get("build", {}).get("mode", "nodebug")
        proj_dir = self._project_dir(project_cfg, root)
        lib_dir = proj_dir / ("debug/bin" if mode == "debug" else "bin")
        root_posix = self._posix_path(root)
        cwd_posix = self._posix_path(cwd)
        lib_posix = self._posix_path(lib_dir)
        # "export OS=" force la branche POSIX du maitre : sous windows/POSIX le shell
        # enfant herite de OS=Windows_NT (Windows), mais on utilise la toolchain POSIX
        # (gcc/make/bash) -> il faut la branche .so/.exe POSIX, pas celle native (powershell).
        parts: list[str] = ["export OS=", f"cd {shlex.quote(root_posix)}"]
        if (root / "Make" / "setup").is_file():
            parts.append(f"source Make/setup {shlex.quote(str(mode))}")
        else:
            self._trace("Make/setup introuvable : variables de session non exportées (build inopérant attendu)")
        # Robustesse : les libs du projet sont dans <proj>/bin même si setup ne couvre
        # que les répertoires du premier niveau.
        parts.append(f"export LD_LIBRARY_PATH=${{LD_LIBRARY_PATH:-}}:{shlex.quote(lib_posix)}")
        parts.append(f"cd {shlex.quote(cwd_posix)}")
        parts.append(("make " + shlex.quote(target)).strip())
        return " && ".join(parts)

    ## @brief Vérifie la présence de make et du répertoire Make/ lorsque configuré.
    #  @param project_cfg Configuration du projet.
    #  @param workdir Répertoire racine du workspace.
    #  @return Dictionnaire d'état {"ready": bool, "make_dir": str, "env": dict}.
    def prepare_env(self, project_cfg: dict, workdir: Path) -> dict:
        env = self._build_env(project_cfg)
        # Le maitre Make/ vit dans le paquet yemaya-make (dependance pip de yemaya) : source de verite
        # unique. Le workspace n'en porte plus ; le scratch le copie du paquet
        # (voir scratch.new). Le build est operant des lors que le paquet est installe.
        make_dir = Path(yemaya_make.make_root())
        return {
            "ready": (make_dir / "Makefile").is_file(),
            "make_dir": str(make_dir),
            "env": env,
        }

    ## @brief Exécute les étapes de build définies dans la configuration du projet.
    #  @param project_cfg Configuration du projet.
    #  @param workdir Répertoire racine (workspace ou scratch).
    #  @return Dictionnaire {"ok": bool, "returncode": int, "log": str}.
    def build(self, project_cfg: dict, workdir: Path) -> dict:
        root = Path(workdir)
        proj_dir = self._project_dir(project_cfg, root)
        env = self._build_env(project_cfg)
        steps = list(project_cfg.get("build", {}).get("steps") or [])
        logs: list[str] = []

        try:
            resolved = [self._step_dir_and_target(project_cfg, root, step) for step in steps]
        except ValueError as exc:
            return {"ok": False, "returncode": 2, "log": str(exc)}
        if not resolved:
            resolved = [(proj_dir, "")]

        for index, (cwd, target) in enumerate(resolved, start=1):
            label = ("make " + target).strip()
            rel = self._relpath(cwd, root)
            self._trace(f"build [{index}/{len(resolved)}] ({rel}) $ {label}")
            # Cible "Linux et windows/POSIX" : on utilise une session bash des que
            # bash est disponible (Linux, WSL, MSYS2). C'est la branche qui source
            # Make/setup (variable MAKE_CMD = maitre + TARGET_DEPS) et fait tourner le
            # contrat TARGET_DEPS. Le shell est COHERENT avec la toolchain (bash MSYS2
            # si MSYS2 detecte) : un bash d'un autre runtime ne propage ni les variables
            # d'env (MAKE_CMD) ni les chemins /tmp a make. Le make natif Windows (sans
            # bash) reste en repli mais ne propage pas MAKE_CMD (build inoperant attendu).
            shell = self._posix_shell()
            if shell:
                # Une session bash par etape : source Make/setup + make, variables de session.
                cmd = self._posix_step_cmd(root, project_cfg, cwd, target)
                proc = subprocess.run(
                    [shell, "-c", cmd],
                    cwd=str(root),
                    env=env,
                    capture_output=True,
                    text=True,
                    errors="replace",
                )
            else:
                # Repli make natif (Windows sans bash) : pas de source setup.bat, donc
                # MAKE_CMD (maitre + TARGET_DEPS) n'est pas injecte aux sous-makes.
                proc = subprocess.run(
                    ["make", target] if target else ["make"],
                    cwd=str(cwd),
                    env=env,
                    capture_output=True,
                    text=True,
                    errors="replace",
                )
            out = (proc.stdout or "") + (proc.stderr or "")
            logs.append(f"$ ({rel}) {label}\n{out}")
            self._trace(f"build [{index}/{len(resolved)}] ({rel}) rc={proc.returncode}")
            if proc.returncode != 0:
                return {
                    "ok": False,
                    "returncode": proc.returncode,
                    "log": "\n".join(logs),
                }

        return {"ok": True, "returncode": 0, "log": "\n".join(logs)}

    ## @brief Exécute les binaires de test configurés et parse les lignes JSON émises.
    #  @param project_cfg Configuration du projet.
    #  @param workdir Répertoire racine (workspace ou scratch).
    #  @param scope Liste optionnelle de noms de binaires de test à exécuter.
    #  @return Rapport normalisé {"results": list[dict], "summary": dict, "fails": list[dict], "log": str}.
    def run_tests(
        self,
        project_cfg: dict,
        workdir: Path,
        scope: list[str] | None = None,
    ) -> dict:
        build_res = self.build(project_cfg, workdir)
        logs: list[str] = [build_res["log"]]
        if not build_res["ok"]:
            fail_entry = {
                "suite": "build",
                "case": "compile",
                "status": "fail",
                "msg": "build failed",
                "file": "",
                "line": 0,
            }
            return {
                "results": [fail_entry],
                "summary": {"total": 1, "passed": 0, "failed": 1},
                "fails": [fail_entry],
                "log": "\n".join(logs),
            }

        build_cfg = project_cfg.get("build", {})
        test_bins = list(scope if scope else build_cfg.get("test_binaries", []))
        test_bindir_rel = build_cfg.get("test_bindir", "")
        bindir = workdir / test_bindir_rel if test_bindir_rel else self._project_dir(project_cfg, workdir)
        env = self._build_env(project_cfg)
        # La fabrique produit bin/<nom><bits>[.exe] ; on essaie le suffixe bits puis le nom brut.
        bits = str(build_cfg.get("bits", 64))
        exe_ext = ".exe" if os.name == "nt" else ""
        # Chargeur natif : les libs du projet (<proj>/bin) passent par LD_LIBRARY_PATH (POSIX).
        mode = build_cfg.get("mode", "nodebug")
        proj_dir = self._project_dir(project_cfg, workdir)
        lib_dir = proj_dir / ("debug/bin" if mode == "debug" else "bin")
        # Chargeur natif : les libs du projet (<proj>/bin) passent par LD_LIBRARY_PATH
        # (ELF/POSIX). Sous PE (windows/POSIX, MSYS2) LD_LIBRARY_PATH est ignore : le
        # DLL est resolu via PATH ou le repertoire de l'exe. On ajoute <proj>/bin au
        # PATH aussi (inoffensif sous Linux, indispensable sous PE).
        env["LD_LIBRARY_PATH"] = str(lib_dir) + os.pathsep + env.get("LD_LIBRARY_PATH", "")
        env["PATH"] = str(lib_dir) + os.pathsep + env.get("PATH", "")

        results: list[dict] = []
        for index, bin_name in enumerate(test_bins, start=1):
            self._trace(f"test [{index}/{len(test_bins)}] {bin_name} (bindir={self._relpath(bindir, Path(workdir))})")
            exe_path = bindir / f"{bin_name}{bits}{exe_ext}"
            if not exe_path.is_file():
                exe_path = bindir / f"{bin_name}{exe_ext}"
            if not exe_path.is_file():
                exe_path = bindir / bin_name
            if not exe_path.is_file():
                msg = f"test binary not found: {exe_path} (tentes {bin_name}{bits}, {bin_name})"
                self._trace(msg)
                results.append({
                    "suite": bin_name,
                    "case": "binary",
                    "status": "fail",
                    "msg": msg,
                    "file": str(exe_path),
                    "line": 0,
                })
                continue

            proc = subprocess.run(
                [str(exe_path)],
                cwd=str(bindir),
                env=env,
                capture_output=True,
                text=True,
                errors="replace",
            )
            stdout = proc.stdout or ""
            stderr = proc.stderr or ""
            logs.append(f"$ {exe_path.name} (rc={proc.returncode})\n{stdout}{stderr}")
            self._trace(f"test [{index}/{len(test_bins)}] {bin_name} rc={proc.returncode}")

            for line in stdout.splitlines():
                line = line.strip()
                if not line.startswith("{"):
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if isinstance(obj, dict) and obj.get("suite") != "__run__":
                    results.append(obj)

            # rc hors {0,1} = plantage (segfault 139, abort 134, binaire absent 127/9009, …) :
            # même avec quelques lignes JSONL émises avant le crash, le binaire est en échec.
            if proc.returncode not in (0, 1):
                results.append({
                    "suite": bin_name,
                    "case": "CRASH",
                    "status": "fail",
                    "msg": f"binaire a plante (code retour {proc.returncode})",
                    "file": str(exe_path),
                    "line": 0,
                })

        fails = [r for r in results if r.get("status") not in ("pass", "ok", "skip")]
        summary = {
            "total": len(results),
            "passed": len(results) - len(fails),
            "failed": len(fails),
        }
        # Aucun cas collecté (aucun binaire configuré, ou tous absents/sans sortie)
        # = on ne peut PAS déclarer le vert (parité avec la fabrique d'origine :
        # is_green exigeait au moins un résultat).
        if not results:
            self._trace("aucun cas de test collecté — résultat ROUGE (absence de preuve de test)")
        return {
            "results": results,
            "summary": summary,
            "fails": fails,
            "empty": not results,
            "log": "\n".join(logs),
        }

    ## @brief Collecte les fichiers C/H, suites de test et AGENTS.md du projet.
    #  @param project_cfg Configuration du projet.
    #  @param workdir Répertoire racine (workspace ou scratch).
    #  @param issue Constat optionnel ciblé en priorité.
    #  @param scope_files Liste optionnelle de fichiers à inclure.
    #  @return Dictionnaire {chemin_relatif: contenu_texte}.
    def collect_context(
        self,
        project_cfg: dict,
        workdir: Path,
        issue: dict | None = None,
        scope_files: list[str] | None = None,
    ) -> dict[str, str]:
        proj_dir = self._project_dir(project_cfg, workdir)
        collected: dict[str, str] = {}

        def _add(rel_path: str) -> None:
            if not rel_path or rel_path in collected:
                return
            full = proj_dir / rel_path
            if full.is_file():
                collected[rel_path] = full.read_text(encoding="utf-8", errors="replace")

        _add("AGENTS.md")
        if issue and issue.get("file"):
            _add(str(issue["file"]))

        if scope_files:
            for rel in scope_files:
                _add(rel)
        else:
            src_dir = proj_dir / "src"
            if src_dir.is_dir():
                for entry in sorted(src_dir.iterdir()):
                    if entry.is_file() and entry.suffix in (".c", ".h"):
                        _add(f"src/{entry.name}")

        for suite in project_cfg.get("test", {}).get("suites", []):
            _add(suite)
            for match in re.finditer(r'#include\s+"([^"/]+\.h)"', collected.get(suite, "")):
                _add("src/" + match.group(1)[:-2] + ".c")

        return collected
