# Planning summary

ReviewBound was planned on 26 November 2026, under the working name ChargeShield. The plan combined earlier drafts by Claude and ChatGPT, and the project owner approved it as the fixed specification (D-001). This summary states its scope and outcome. The original text is kept unchanged in the private development repository, with SHA-256 `e5a09f0bb58feaa93be523e84c58a23b51d252dbffa373872caf723112f7e53b`.

## Planned product

A review tool for one class of loss: payments carrying the IEEE-CIS fraud label. It ranks payments, fills a queue under a fixed daily capacity, shows the evidence available at that time, records the reviewer's decision, and only then reveals the outcome. The model is compared with simple rules on later periods at equal capacity.

## Scope and outcome

| ID | Planned feature | Outcome |
|---|---|---|
| F1 | Dataset intake | Completed |
| F2 | Point-in-time features | Completed |
| F3 | Rules baseline | Completed |
| F4 | Model ladder | Completed |
| F5 | Fixed review policy | Completed |
| F6 | Evaluation method | Completed |
| F7 | Evaluation report | Completed. The trained candidate did not meet the acceptance criteria |
| F8 | Replay and case detail | Completed |
| F9 | Decisions and audit record | Completed |
| F10 | Policy Lab | Completed |
| F11 | Razorpay Test Mode adapter | Completed, separate from model evidence |
| F12 | Synthetic group investigation | Deferred |
| F13 | Feature drift panel | Deferred |
| F14 | Language-model case summary | Not activated. Case explanations use fixed sentences |

Current status of each item: [requirements register](REQUIREMENTS.md#2-original-features-f1-to-f14).

## Planned evaluation rules

- Separation by time into about 60% training, 20% validation and 20% final test
- Inputs from earlier payments only, and no labels in any input
- Capacity as a share of daily volume, chosen on validation
- One opening of the final test, on fixed choices

## Exclusions

The plan excluded automatic blocking, refunds, real card data, graph neural networks and any tool that probes or evades a fraud system. Later decisions added a merchant backend, including refund confirmation. That work is frozen and has no released interface ([D-028](DECISIONS.md#d-028-ml-first-reviewbound)).
