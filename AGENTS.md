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

User instructions and the current task override these workflow defaults.
