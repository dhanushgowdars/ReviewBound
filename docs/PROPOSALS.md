# Proposed changes — not approved

The blueprint remains authoritative. Add proposals here with the problem, evidence, impact on scope, and an explicit owner decision when one arrives.

| ID | Proposal | Evidence needed | Status |
| --- | --- | --- | --- |
| P-001 | Add an evidence-sufficiency indicator and measure performance on records with missing identity data. | Validation results by missing-identity cohort; demonstrable reviewer action. | Proposed only; do not build without owner acceptance. |
| P-002 | Rename public-facing product from the working name ChargeShield. | Owner's preferred name plus a basic collision check; no code work depends on the name. | Accepted as ReviewBound; recorded in D-005. |

## Buildathon participant lessons retained at the owner's request

These are planning and walkthrough notes, not evidence that another participant's features caused selection. The first three refine already planned ReviewBound features; they do not add product scope or claim implementation.

| Existing feature | Refinement to carry forward | Evidence boundary |
| --- | --- | --- |
| F8 case view and F10 policy lab | Explain merchant impact in plain language: the transaction's amount in dataset USD and whether its dataset fraud label was found or missed are measured from the benchmark. Review time/cost, customer friction, fees, and the fraction of loss a review could prevent are stated assumptions for a scenario, not observed savings. Show the inputs beside any estimate. | No real merchant fee, intervention outcome, or prevented loss is present in IEEE-CIS. |
| F11 Test Mode adapter | Include one required graceful-failure example in the final walkthrough: reject an invalidly signed webhook or safely ignore a duplicate, and show the corresponding audit record. | Use Test Mode evidence only; the audit must not expose webhook secrets or raw payment data. This demonstrates integration handling, not fraud detection. |
| F8/F10 final walkthrough | Rehearse a missed dataset-fraud-label case and an unnecessary review in merchant terms: what the queue did, what a reviewer could inspect, and where the evidence stops. | Historical labels do not prove a review would have prevented loss or that a real merchant would see the same outcomes. |

## Future work proposed for later review

| ID | Deferred idea | Why deferred | Status |
| --- | --- | --- | --- |
| P-003 | Return-risk model | Returns are a different loss class; this benchmark has no return outcomes. It would require a permitted labeled source, separate target and evaluation, and owner scope approval. | Deferred; not part of F1–F11. |
| P-004 | Real abuse-ring claim from masked attributes | Masked card, address, and email-domain values are proxy attributes, not verified identities. Their linkage cannot substantiate a real-person or real-ring claim. The existing optional F12 is synthetic and explicitly labeled as such. | Deferred; no real-ring claim. |
| P-005 | Slack alerts | External notification adds credentials, delivery/privacy handling, and workflow scope without improving the Phase 0 evidence or core reviewer decision. Reconsider only after the measured core and audit workflow work. | Deferred; no integration approved. |
