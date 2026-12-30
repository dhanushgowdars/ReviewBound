# ReviewBound working rules

Read `docs/PROGRESS.md`, `docs/ROADMAP.md`, `docs/blueprint.md`, and the current task in `docs/phases/` before editing. The source blueprint uses an earlier working name; ReviewBound is the approved public name.

- Implement only the assigned task ID. Respect its allowed files and out-of-scope list. Ask for a task amendment if the task cannot be completed within those limits.
- Treat `docs/blueprint.md` as immutable and `docs/DECISIONS.md` as owner-controlled. Record only decisions the owner has explicitly accepted; put unaccepted ideas in `docs/PROPOSALS.md` with evidence and impact.
- Preserve existing work. Inspect Git status and the diff before editing; never erase another task's changes. Use a task branch and a small commit after its gate passes.
- For behavior, write a meaningful failing acceptance test before implementation when practical. Do not add tests that merely mirror an implementation or for documentation-only work.
- Run the task's acceptance checks, inspect failures, and report exact commands and results. Never weaken a test to make a task pass.
- If the same failure repeats after two reasoned fixes, record the attempts and blocker in `docs/PROGRESS.md`, then stop that task and investigate the cause before more edits.
- Keep benchmark metrics, synthetic demonstrations, and Razorpay Test Mode outcomes separate. Never claim observed financial savings from assumed costs.
- Finish each task with `docs/PROGRESS.md` updated: done, next task, open problems, test evidence, and commit reference when available.

## Before starting a step

Full rules: the development workflow. Order of work: [the eight steps of D-028](docs/V1_RELEASE_PLAN.md#1110-correction-of-27-december-2026-d-028). They replace the order of the [ten stages](docs/V1_RELEASE_PLAN.md#111-the-ten-stages) for the work that remains. Every requirement: [REQUIREMENTS.md](docs/REQUIREMENTS.md).

- Start from the exact current `main` of the private `ReviewBound-dev`, with a clean tree and green CI. If you cannot, stop.
- On the owner's laptop, use `dev-main`. Local `main` follows the public repository. Never build on it.
- Check the active-work table in `docs/PROGRESS.md`. One owner per step, and no shared files between active branches.
- **Merged is not verified.** Say "needs laptop check" when private data is required. The owner may run such a check without Claude Code, from a reviewed and merged script.
- Models score only the data they were made for. N3 and A0 never score merchant, synthetic or Test Mode payments.
- Backend and AI contracts come before screens. Do not build a screen before the contract freeze.
- Never delete a requirement. Change its status and give the reason.
- Opening the final test, activating N3, calling a model provider, any payment action and any public release each need the owner's separate yes.
- Run `python scripts/check_docs.py` before every push.

## After every completed and verified milestone

Owner's rule, 25 December 2026 (D-013):

1. Run the required tests.
2. Update `docs/REQUIREMENTS.md`, `docs/PROGRESS.md`, `docs/V1_RELEASE_PLAN.md`, `docs/ROADMAP.md`, `docs/DECISIONS.md` and any other affected document.
3. Preserve the supporting evidence.
4. Make one focused commit. The owner is the author. No co-author or tool credit lines.
5. Push the approved milestone branch to the private repository, by name: `git push dev BRANCH:BRANCH`. In a cloud checkout of that repository the remote is called `origin`. Never use `--all`, `--mirror` or `--force`.
6. Check that the remote commit is the same as the local one.
7. Report the branch, the commit and the CI status.

**Never** merge unreviewed work into `main`, push to the public `dhanushgowdars/ReviewBound` without a separate approval, or add datasets, models, scores, labels, database files or `.env` files to Git. In the cloud, also follow the cloud rules.

User instructions and the current task override these workflow defaults.
