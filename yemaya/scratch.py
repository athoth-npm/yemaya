## @file scratch.py
#  @brief Gestion d'espaces de travail isolés (scratch) pour les compilations et tests d'essai.
#  @author Romain Légault
#  @version 0.1.0
#  @copyright (c) Copyright Romain Légault. Tous droits réservés.

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile
from typing import Any

from .make_home import find_make_home


## @class ScratchEnv
#  @brief Représente un espace isolé temporaire copié depuis le workspace.
@dataclass
class ScratchEnv:
    ## @var root
    #  @brief Répertoire racine du scratch.
    root: Path
    ## @var proj
    #  @brief Répertoire du projet à l'intérieur du scratch.
    proj: Path

    ## @brief Supprime proprement le répertoire scratch temporaire.
    def dispose(self) -> None:
        if self.root.exists():
            shutil.rmtree(self.root, ignore_errors=True)


## @brief Filtre d'ignorance du scratch (par nom et par nom de répertoire courant).
#  @details Les artefacts générés (bin/, debug/, tmp/, include/ générés, .o) ne sont JAMAIS
#           copiés : un binaire ancien ne doit jamais masquer une reconstruction à jour.
#           Exception : Make/include (declare.h) et Common/include sont des sources
#           (déclaration publique du maître / en-tête global) et sont conservés.
#  @param dirpath Répertoire courant parcouru par copytree.
#  @param names Noms d'entrées du répertoire courant.
#  @return Ensemble des noms à ignorer.
def _ignore(dirpath: str, names: list[str]) -> set[str]:
    current = Path(dirpath).name
    kept: set[str] = set()
    for name in names:
        if name in (".git", ".svn", ".hg", "node_modules", "__pycache__", ".pytest_cache"):
            kept.add(name)
        elif name in ("bin", "debug", "tmp"):
            kept.add(name)
        elif name == "include" and current not in ("Make", "Common"):
            kept.add(name)
        elif name.endswith((".o", ".obj")):
            kept.add(name)
    return kept


## @brief Détecte les répertoires frères référencés par les Makefiles du projet.
#  @details Le maître délègue la construction des libs externes par sous-make
#           (%/bin/lib% : FORCE -> make -C <dir frère>) et copie les headers externes
#           (%.h : <dir frère>/src -> <dir frère>/include) : les chemins ../<X> (ou
#           ../../<X> depuis test/) présents dans les Makefiles du projet désignent des
#           répertoires qui doivent exister dans le scratch. Le premier composant après
#           la suite de ../ est un candidat ; seul un candidat pointant vers un dossier
#           existant du premier niveau du workspace est conservé (sinon ../bin/... et
#           ../include/... — chemins internes au projet — seraient traités comme frères).
#           Balayage statique, aucun LLM.
#  @param proj_dir Répertoire du projet dans le workspace.
#  @param workspace Racine du workspace.
#  @return Liste triée des répertoires frères existants référencés.
def _sibling_refs(proj_dir: Path, workspace: Path) -> list[str]:
    refs: set[str] = set()
    for makefile in (proj_dir / "Makefile", proj_dir / "test" / "Makefile"):
        if makefile.is_file():
            try:
                text = makefile.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            for match in re.finditer(r"(?:^|[\s\"'(])(?:\.\./)+([A-Za-z0-9_\-]+)", text):
                refs.add(match.group(1))
    return sorted(r for r in refs if (workspace / r).is_dir())


## @brief Copie un projet (et le maître Make/ + Common/ + frères référencés) dans un scratch isolé.
#  @details Le scratch reproduit la structure du workspace : le maître (Make/Makefile,
#           copié depuis le template du package) attend Make/setup pour exporter la
#           variable MAKE_CMD (contrat TARGET_DEPS), et la règle %.h: du maître copie
#           les headers externes (ex. Common/src/numeric.h -> Common/include/numeric.h).
#  @param global_cfg Configuration globale.
#  @param project_cfg Configuration du projet.
#  @return Instance ScratchEnv prête à l'emploi.
def new(global_cfg: dict[str, Any], project_cfg: dict[str, Any]) -> ScratchEnv:
    scratch_base = Path(global_cfg.get("scratch", {}).get("root") or tempfile.gettempdir())
    scratch_base.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="yemaya_scratch_", dir=str(scratch_base)))

    ws = Path(global_cfg["workspace"])
    rel_proj = str(project_cfg.get("path", project_cfg["name"]))
    src_proj = ws / rel_proj

    def _copy(name: str) -> None:
        src = ws / name
        if src.is_dir() and name != rel_proj:
            shutil.copytree(src, root / name, ignore=_ignore, dirs_exist_ok=True)

    # Make/ : le maitre est un outil STANDALONE (repo git Make) que l'utilisateur
    # place ou il veut — yemaya le REFERENCE (YEMAYA_MAKE_HOME, puis MAKE_CMD ;
    # voir make_home). Le scratch copie TOUJOURS le maitre a chaque build. Sans
    # Make/setup le build est inoperant, d'ou cette copie systematique.
    make_root = find_make_home()
    if make_root is not None:
        shutil.copytree(make_root, root / "Make", dirs_exist_ok=True)
    # Common/ : headers globaux partagés (ex. src/numeric.h) consommés par la règle
    # %.h: du maître — no-op si le workspace ne porte pas de Common/.
    _copy("Common")
    # Frères référencés (../<X> dans les Makefiles) : libs/headers de projets voisins.
    if src_proj.is_dir():
        for ref in _sibling_refs(src_proj, ws):
            if ref not in ("Make", "Common"):
                _copy(ref)

    dst_proj = root / rel_proj
    dst_proj.parent.mkdir(parents=True, exist_ok=True)

    if src_proj.is_dir():
        shutil.copytree(src_proj, dst_proj, ignore=_ignore, dirs_exist_ok=True)
    else:
        dst_proj.mkdir(parents=True, exist_ok=True)

    return ScratchEnv(root=root, proj=dst_proj)

## @brief Transfère le répertoire scratch local vers l'hôte Linux via tar over SSH.
#  @param global_cfg Configuration globale (section remote).
#  @param scratch_root Racine locale du scratch à transférer.
def transfer_scratch(global_cfg: dict[str, Any], scratch_root: Path) -> None:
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
