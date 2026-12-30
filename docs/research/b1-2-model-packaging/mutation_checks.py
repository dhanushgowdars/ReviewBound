"""B1.2 mutation checks: switch off one check in a throwaway copy, then run the package tests.

  python docs/research/b1-2-model-packaging/mutation_checks.py REPOSITORY SCRATCH_FOLDER

Copies REPOSITORY (without .git and web) to SCRATCH_FOLDER for each mutant and deletes it at the
end. Never edits REPOSITORY. Result on 25 December 2026: 23 of 23 caught.
"""
import shutil, subprocess, sys, os, json
from pathlib import Path
SRC = Path(sys.argv[1]).resolve()
WORK = Path(sys.argv[2]).resolve()
if WORK == SRC or SRC in WORK.parents:
    raise SystemExit("the scratch folder must be outside the repository")
MUTANTS = [
  ("model hash not compared", "if sha256(files[MODEL_FILE]).hexdigest() != expected.model_sha256:", "if False:"),
  ("encoder hash not compared", "if sha256(files[ENCODER_FILE]).hexdigest() != expected.encoder_sha256:", "if False:"),
  ("manifest equality skipped", "    if manifest != wanted:\n", "    if False:\n"),
  ("canonical form skipped", "    if data != canonical_json(wanted):", "    if False:"),
  ("kind not compared", '    if manifest.get("kind") != expected.kind:', "    if False:"),
  ("version check accepts any", "if manifest.get(\"manifest_version\") not in SUPPORTED_MANIFEST_VERSIONS or", "if False and"),
  ("code order not checked", "if [codes[text] for text in sorted(codes)] != list(range(1, len(codes) + 1)):", "if False:"),
  ("duplicate codes allowed", "if sorted(codes.values()) != list(range(1, len(codes) + 1)):", "if False:"),
  ("content hash not compared", 'if encoder.describe()["sha256"] != expected.encoder_content_sha256:', "if False:"),
  ("category code range not checked", "if info != \"none\" and not all(_code_text(part, highest) for part in info.split(\":\")):", "if False:"),
  ("categorical positions not checked", 'if settings.get("categorical_feature", "") != ",".join(map(str, encoder.categorical)):', "if False:"),
  ("runtime not checked", "        if installed[name] != RUNTIME[name]:", "        if False:"),
  ("sources not checked", "        if sha256((root / relative).read_bytes()).hexdigest() != wanted:\n            raise PackageRefused(f\"a file that defines", "        if False:\n            raise PackageRefused(f\"a file that defines"),
  ("extra files allowed", "    if extra := sorted(present - names):", "    if extra := []:"),
  ("links followed", "    if not stat.S_ISREG(before.st_mode):", "    if False:"),
  ("late overwrite check removed", "        if os.path.lexists(destination):", "        if False:"),
  ("early overwrite check removed (second layer remains)", "    if os.path.lexists(target):\n        raise PackageRefused(\"the destination already exists", "    if False:\n        raise PackageRefused(\"the destination already exists"),
  ("repository destination allowed", "    if target.is_relative_to(repository) and not any(", "    if False and not any("),
  ("approved record not checked", "    if expected.kind == APPROVED:\n        check_approved_record(root)", "    if False:\n        check_approved_record(root)"),
  ("synthetic may reuse approved hashes", "            if {self.model_sha256, self.encoder_sha256, self.encoder_content_sha256} & {", "            if set() & {"),
  ("unseen code becomes missing", "values[:, position[name]] = [vocabulary.code(_text(vector[name])) for vector in vectors]", "values[:, position[name]] = [vocabulary.codes.get(_text(vector[name]), 0) for vector in vectors]"),
  ("fit record not checked", "    _check_fit_record(files, encoder, expected)", "    pass"),
  ("no verification before rename", "        verified = verify_package(building, expected, root=root)", "        verified = None"),
]
results = []
for name, old, new in MUTANTS:
    if WORK.exists(): shutil.rmtree(WORK)
    shutil.copytree(SRC, WORK, ignore=shutil.ignore_patterns(".git", "__pycache__", "web"))
    target = WORK / "core/n3_package.py"
    text = target.read_text()
    if text.count(old) != 1:
        results.append((name, "PATTERN NOT FOUND", text.count(old))); continue
    target.write_text(text.replace(old, new))
    run = subprocess.run([sys.executable, "-m", "unittest", "tests.test_n3_package"], cwd=WORK,
                         capture_output=True, text=True, timeout=600)
    tail = run.stderr.strip().splitlines()[-1]
    results.append((name, "caught" if run.returncode else "SURVIVED", tail))
for r in results: print(r)
print(sum(r[1] == "caught" for r in results), "of", len(results), "caught")
shutil.rmtree(WORK)
