# Owner decisions

Only the project owner accepts a blueprint or scope change here. An agent may propose changes in `PROPOSALS.md` but must not edit this file after initial setup.

| ID | Decision | Basis |
| --- | --- | --- |
| D-001 | Use the uploaded **ChargeShield Final Blueprint (Track 02, AI Risk Manager)** as the frozen specification. The public name is still a working name. | Owner explicitly locked the final blueprint. |
| D-002 | Rank a day's transactions after that day's batch closes; do not use transactions from later in the day to explain an earlier decision. | Clarification accepted in the lock discussion. |
| D-003 | Replay, case detail, human decision, audit log, and policy lab are required product work, even if the blueprint calls some of them “should have.” | Clarification accepted in the lock discussion. |
| D-004 | Razorpay Test Mode is a separate integration proof and is never used as a source of fraud-detection accuracy. | Clarification accepted in the lock discussion. |
| D-005 | Use **ReviewBound** as the public product and repository name. Preserve the original blueprint text and checksum as historical source; use this decision and `docs/ROADMAP.md` for the approved name. | Owner accepted the ReviewBound roadmap and authorized the project start. |
| D-006 | Target F1–F11 as the complete product. F12–F14 remain optional after the core and integration gates. Disclose a genuine F11 feasibility blocker rather than inventing integration proof. | Owner emphasized a complete reviewer product and Razorpay Test Mode proof; captured in the accepted roadmap. |

**Decision boundary:** D-002 concerns daily *queue selection*. Transaction features must still be point-in-time. Within a closed batch, the ranking may use each transaction's frozen score, but scoring must not use future transactions or labels.
