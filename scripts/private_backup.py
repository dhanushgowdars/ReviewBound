"""Copy the private evidence that Git does not hold, and prove that the copy is complete.

  python scripts/private_backup.py create  E:/ReviewBound-Private     new dated folder inside it
  python scripts/private_backup.py verify  E:/ReviewBound-Private/20261225-120000
  python scripts/private_backup.py restore E:/ReviewBound-Private/20261225-120000 D:/somewhere/new

`create --only essential` leaves out the 1.5 GB of research models. The copy holds models, scores,
labels and payments, so keep it on storage only you control. It never copies the raw dataset, .env
files or databases. Nothing is overwritten or deleted.
"""

from __future__ import annotations

import argparse
from datetime import datetime
import hashlib
import os
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
REBUILT = ROOT.parent / "ReviewBound-Reconstruction"
# Name in the backup, folder or file, and whether it is part of "essential".
SOURCES = (
    ("ReviewBound/data/processed/m4b", ROOT / "data/processed/m4b", True),
    ("ReviewBound/artifacts/p1_t5_full", ROOT / "artifacts/p1_t5_full", True),
    ("ReviewBound/artifacts/p2_t2_lightgbm_full", ROOT / "artifacts/p2_t2_lightgbm_full", True),
    ("ReviewBound/artifacts/p2_t3_stability_full", ROOT / "artifacts/p2_t3_stability_full", True),
    ("ReviewBound/artifacts/p2_t4_selection", ROOT / "artifacts/p2_t4_selection", True),
    ("ReviewBound/artifacts/p4_t6_policy_lab", ROOT / "artifacts/p4_t6_policy_lab", True),
    ("ReviewBound/artifacts/t1_screenshots", ROOT / "artifacts/t1_screenshots", True),
    # The only original November files that survived. The rest of this folder is links.
    ("ReviewBound/data/processed/p2-t5-clean/artifacts/p2_t4_selection",
     ROOT / "data/processed/p2-t5-clean/artifacts/p2_t4_selection", True),
    ("ReviewBound/data/processed/cohort_manifest.json", ROOT / "data/processed/cohort_manifest.json", True),
    ("ReviewBound/data/processed/inventory.json", ROOT / "data/processed/inventory.json", True),
    ("ReviewBound/data/processed/split_manifest.json", ROOT / "data/processed/split_manifest.json", True),
    ("ReviewBound/data/processed/m2-training-only", ROOT / "data/processed/m2-training-only", True),
    # The logistic and tree models exist only here.
    ("ReviewBound-Reconstruction/artifacts", REBUILT / "artifacts", True),
    ("ReviewBound-Reconstruction/docs/P4_T9_PENDING_RECONSTRUCTION_DECISION.md",
     REBUILT / "docs/P4_T9_PENDING_RECONSTRUCTION_DECISION.md", True),
    ("ReviewBound/artifacts/experiments", ROOT / "artifacts/experiments", False),
)
LIST = "MANIFEST.sha256"


class Refused(RuntimeError):
    pass


def sha256(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def _linked(path: Path) -> bool:
    return path.is_symlink() or path.is_junction()


def files(sources=SOURCES, only_essential=False) -> dict[str, Path]:
    """Every file to copy. A missing source stops the backup instead of making a partial one."""
    found = {}
    for name, source, essential in sources:
        if only_essential and not essential:
            continue
        if not source.exists():
            raise Refused(f"missing: {source}")
        if source.is_file():
            found[name] = source
            continue
        for folder, inside, names in os.walk(source):
            here = Path(folder)
            linked = [here / n for n in (*inside, *names) if _linked(here / n)]
            if _linked(here) or linked:
                raise Refused(f"a link would copy files from elsewhere: {linked or here}")
            for file in names:
                if file == "run.lock":
                    continue
                if file.startswith(".env"):
                    raise Refused(f"settings files are never copied: {here / file}")
                path = here / file
                found[f"{name}/{path.relative_to(source).as_posix()}"] = path
    return found


def create(parent: Path, sources=SOURCES, only_essential=False) -> Path:
    parent = parent.resolve()
    if parent == ROOT or ROOT in parent.parents:
        raise Refused("choose a folder outside the repository")
    wanted = files(sources, only_essential)
    size = sum(path.stat().st_size for path in wanted.values())
    parent.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(parent).free < size * 1.1:
        raise Refused(f"not enough space: {size / 1e9:.2f} GB is needed")
    target = parent / datetime.now().strftime("%Y%m%d-%H%M%S")
    target.mkdir()
    lines = []
    for name, path in sorted(wanted.items()):
        digest, copy = sha256(path), target / name
        copy.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, copy)
        lines.append(f"{digest} *{name}\n")
    # Written last, so an interrupted copy has no list and fails `verify`.
    (target / LIST).write_text("".join(lines), encoding="utf-8", newline="\n")
    print(f"{len(lines)} files, {size / 1e9:.2f} GB, in {target}")
    verify(target)
    return target


def verify(folder: Path) -> dict[str, str]:
    listed = {}
    if not (folder / LIST).is_file():
        raise Refused(f"{folder} has no {LIST}: not a finished backup")
    for line in (folder / LIST).read_text(encoding="utf-8").splitlines():
        digest, name = line.split(" *", 1)
        if Path(name).is_absolute() or ".." in Path(name).parts:
            raise Refused(f"unsafe name in the list: {name}")
        listed[name] = digest
    present = {path.relative_to(folder).as_posix() for path in folder.rglob("*") if path.is_file()} - {LIST}
    if present != set(listed):
        raise Refused(f"missing or extra files: {sorted(present ^ set(listed))[:5]}")
    changed = [name for name, digest in listed.items() if sha256(folder / name) != digest]
    if changed or not listed:
        raise Refused(f"changed files: {changed[:5]}")
    print(f"{len(listed)} files match. List SHA-256: {sha256(folder / LIST)}")
    return listed


def restore(folder: Path, target: Path) -> None:
    """Restore into a new folder. Move files into place by hand after checking them."""
    if target.exists():
        raise Refused(f"{target} already exists. Choose a new folder")
    verify(folder)
    shutil.copytree(folder, target)
    verify(target)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=("create", "verify", "restore"))
    parser.add_argument("folder", type=Path)
    parser.add_argument("target", type=Path, nargs="?")
    parser.add_argument("--only", choices=("essential",))
    asked = parser.parse_args()
    if (asked.action == "restore") != (asked.target is not None):
        parser.error("only restore needs a second folder")
    try:
        if asked.action == "create":
            create(asked.folder, only_essential=asked.only == "essential")
        elif asked.action == "verify":
            verify(asked.folder)
        else:
            restore(asked.folder, asked.target)
    except Refused as error:
        raise SystemExit(f"Refused: {error}")


if __name__ == "__main__":
    main()
