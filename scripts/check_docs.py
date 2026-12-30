"""Check the project documents before a push. Uses only the standard library, and changes nothing.

  python scripts/check_docs.py

It fails if a requirement ID is missing or repeated in docs/REQUIREMENTS.md, a register row has an
ID that is not listed below, a link in a tracked document is broken, a frozen file changed, or a
private file type or Razorpay key is tracked.
"""

from __future__ import annotations

from collections import Counter
from hashlib import sha256
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
REGISTER = "docs/REQUIREMENTS.md"


def _numbered(prefix: str, last: int, width: int = 0) -> list[str]:
    return [f"{prefix}{number:0{width}d}" for number in range(1, last + 1)]


# Raise a number when an ID is added. Never lower one.
REQUIRED = [
    *_numbered("F", 14), *_numbered("FA-", 50, 2), *_numbered("B1.", 7), *_numbered("B", 12),
    *_numbered("P", 10), *_numbered("TB-", 13), *_numbered("D-", 31, 3), *_numbered("P-", 38, 3),
    *_numbered("LC-", 13), *(f"S{number}" for number in range(14)),
    *"T0 T1 T2a T2b T2c T3a T3b T4 T5 T6A T6B T7".split(),
]
# What a requirement ID looks like. A register row with such an ID must be in REQUIRED.
FAMILY = re.compile(r"(?:FA-|B1\.|TB-|LC-|D-|P-|[FBPS])\d+|T\d[A-Za-z]?")
# Approved contracts and finished evidence. A change needs a new version, not a new hash here.
FROZEN = {
    "docs/blueprint.md": "e5a09f0bb58feaa93be523e84c58a23b51d252dbffa373872caf723112f7e53b",
    "docs/FEATURE_CONTRACT.md": "d91cee1e80c1a7a091ae5e87b6df3963b6648205300920021fbee22f21c4fbee",
    "docs/FEATURE_CONTRACT_V2.md": "1b293cabc9be39f1a8057af822d255b2f753fa8dd782ed030c7472fe21781f4c",
    "docs/EVALUATION_CONTRACT.md": "5f34c5a0a3ea523bd72b5f967ac92e7b3d29d9c420c1a9f9472fbeda82a99c3b",
    "docs/research/m4-model-selection/M4B_PROTOCOL.md": "da68c5d4598e4e40ad6340d805d999a365caf1f16d74c00b224504e21794d6c3",
    "docs/research/m4-model-selection/m4b_frozen.json": "d2b5af4e06e935998b8495201e1c0a3a181506448f8fdbe0b47f5d530ea59030",
    "docs/research/m4-model-selection/m4b_result.json": "10063cb919f104fe4c789b842ceab55cb755547f103b76177aaac4b7ef3ee93a",
}
PRIVATE = re.compile(
    r"^(data|artifacts)/|(^|/)\.env(?!\.example$)|\.(csv|parquet|joblib|pkl|f8|db|sqlite3?|dump|pem|key)$",
    re.IGNORECASE)
KEY = re.compile(rb"rzp_live_[A-Za-z0-9]{8,}|rzp_test_[A-Za-z0-9]{14}\b")
LINK = re.compile(r"\[[^\]\n]*\]\(([^)\s]+)\)")


def missing_ids(text: str) -> list[str]:
    """Every required ID must start exactly one table row."""
    rows = Counter(re.findall(r"^\| ([A-Z][A-Za-z0-9.-]*) \|", text, re.MULTILINE))
    return [f"{REGISTER}: {name} has {rows[name]} rows, needs 1" for name in REQUIRED
            if rows[name] != 1]


def unlisted_ids(text: str) -> list[str]:
    """A new row is protected only once REQUIRED names it."""
    rows = set(re.findall(r"^\| ([A-Z][A-Za-z0-9.-]*) \|", text, re.MULTILINE))
    return [f"{REGISTER}: {name} is not in REQUIRED. Raise its number in scripts/check_docs.py"
            for name in sorted(rows - set(REQUIRED)) if FAMILY.fullmatch(name)]


def anchors(text: str) -> set[str]:
    """The heading anchors GitHub makes."""
    found: Counter[str] = Counter()
    result = set()
    for heading in re.findall(r"^#{1,6} +(.+?) *#*$", _without_code(text), re.MULTILINE):
        heading = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading)
        name = re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")
        result.add(f"{name}-{found[name]}" if found[name] else name)
        found[name] += 1
    return result


def _without_code(text: str) -> str:
    return re.sub(r"^```.*?^```", "", text, flags=re.MULTILINE | re.DOTALL)


def broken_links(files: list[str]) -> list[str]:
    problems = []
    for name in (file for file in files if file.endswith(".md")):
        for target in LINK.findall(_without_code((ROOT / name).read_text(encoding="utf-8"))):
            if re.match(r"[a-z]+:", target):
                continue
            path, _, anchor = unquote(target).partition("#")
            place = ((ROOT / name).parent / path).resolve() if path else ROOT / name
            if not place.exists():
                problems.append(f"{name}: no file for {target}")
            elif anchor and place.suffix == ".md" and anchor not in anchors(
                    place.read_text(encoding="utf-8")):
                problems.append(f"{name}: no heading for {target}")
    return problems


def changed_frozen_files() -> list[str]:
    return [f"{name}: frozen file changed" for name, expected in FROZEN.items()
            if sha256((ROOT / name).read_bytes()).hexdigest() != expected]


def private_files(files: list[str]) -> list[str]:
    problems = [f"{name}: private file type is tracked" for name in files if PRIVATE.search(name)]
    return problems + [f"{name}: looks like a Razorpay key" for name in files
                       if KEY.search((ROOT / name).read_bytes())]


def main() -> int:
    listed = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=ROOT, check=True, capture_output=True).stdout.decode()
    files = [name for name in listed.split("\0") if name and (ROOT / name).is_file()]
    register = (ROOT / REGISTER).read_text(encoding="utf-8")
    problems = [
        *missing_ids(register), *unlisted_ids(register), *broken_links(files),
        *changed_frozen_files(), *private_files(files)]
    print("\n".join(problems) or f"PASS {len(REQUIRED)} requirement IDs, {len(files)} files")
    return bool(problems)


if __name__ == "__main__":
    sys.exit(main())
