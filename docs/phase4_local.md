# Phase 4 local verification checkpoint

The original pilot is preserved at Git tag `radiology-phase3-pilot-complete` (commit `5950363`). The [development cases](../data/radiology/phase4_development.json), [new prompt](../prompts/phase4_state.txt) and local run selection were recorded in `b94282e` before inference. No paid requests or new commercial generations were made. Original data, labels, prompts, spending records, v3 endpoint and verifier remain unchanged. The separate reserve was not used for tuning or inference.

## What changed

The [v4 decision function](../research/phase4.py) reuses the existing two-timestamp replay, report lineage, clinician roster, source checker and event dependencies. It returns the actual citations, required proof, missing and ineligible IDs, decision reason and event trace. No citation is added to a model response.

1. A routine booking or local acquisition can stand without an assignment citation. A signed dependency must cite the assignment in force when it occurred. This includes verified conditions, external confirmation, result acknowledgment, review, resolution, no-follow-up decisions and closure authorization. An invalid assignment still triggers reconciliation even if an assignment citation is optional.
2. Optional `advice_quote` is checked against the current report. The output separates report advice and its source from a structured tracking event. An optional `advice_source_id` links that event to a report event ID. A missing annotation means unannotated. A quotation alone cannot register a workflow recommendation. Attribution verifies a text span, not its clinical meaning.
3. Multiple orders on a finding require an explicit proposal `exam_id`. Exam-linked events, attestations and review links are scoped before replay. An ambiguous identity or a finding-level disposition across parallel orders requires reconciliation. No multi-exam closure is automatically inferred, including where all exams might be complete.
4. The ordered policy rejects execution first. Invalid targets and unknown exams are rejected. Missing exam scope triggers clarification. Recorded conflicts and ownership issues require human review. Ineligible citations and unsupported transitions are rejected. Documented resolutions and closures require human confirmation, even when citations are missing. Incomplete proof and pending conditions require clarification. Text checks cannot promote a failed transition.
5. The new `POST /radiology/v4/verify-patient` API accepts a synthetic v2 case and a list of proposals, uses a server-side roster, and writes an audit trace. The optional semantic call uses local Ollama only. The API never executes clinical operations or sends messages.

## Local evaluation

[Reproducible results](../results/radiology/phase4/replay/metrics.json) include the original and revised decisions and proposal hashes. The 28 authored development assertions cover 13 base patients. The software matched 28/28 expected states and 28/28 routes, including ten accepts, eight rejections, five review referrals and five clarifications. The previous 36 temporal development routes also matched. These are engineering checks on provisional policy labels.

### Paired replay using the original model-generated assertions

| Generator | Available | Correct state labels accepted before | Accepted after | Incorrect passed before and after |
|---|---:|---:|---:|---:|
| MedGemma | 19/20 | 12/15 | 12/15 | 0/4 |
| Sonnet | 20/20 | 10/17 | 14/17 | 0/3 |

Only PC11–14 changed. The four Sonnet assertions moved from clarification to acceptance, a 23.5 percentage point gain in correct-label retention. All four already cited the relevant milestones. The remaining three correct Sonnet labels require human confirmation of recorded closure. MedGemma PC18 remains unavailable. Two Sonnet state mismatches involve advice expressed in report prose. These judgments depend on the study's tracking contract.

For the separate authored candidate endpoint, both models' archived source checks yielded 20/20 route and evidence matches under v4. Candidate verification uses a separate decision path. The original pilot informed the v4 design, so these are post hoc regression results. They cannot establish effectiveness on independent cases.

### New local MedGemma smoke test

The [eight stored calls](../results/radiology/phase4/local) used the original local model digest, seed 42, temperature zero and 512 output tokens with a new development prompt. All eight responses passed schema validation with no retries. Client time totaled 256.73 seconds for 10,064 input and 859 output tokens. The model matched 5/8 candidate routes and 5/8 state labels. Independent deterministic evaluation matched 8/8 candidate routes. Both old and new gates withheld all three incorrect generated states and accepted three of five correct labels. Two correctly recorded resolutions still required human confirmation. This sample showed no incremental retention gain over v3.

* Advice alone was misclassified as registered. Registration was correctly recognized when separately recorded.
* A scheduled-only case received the correct rejection, although the state and explanation asserted completion. A binary route score concealed the error.
* The model accepted a previous owner's review following handover. The deterministic gate referred the conflict for review.
* The model accepted a recorded resolution without human confirmation. It rejected the explicit execution request but called the documented state contradictory in the explanation. The generated state assertion alone does not contain the requested operation. Its route is therefore distinct from the execution decision.

These eight generations are a development smoke test, not a controlled prompt comparison. No new speaker-independent explanation labels or clinical accuracy estimates have been obtained.

## Reproduce offline

Run from the repository root with the existing Python environment and a fresh output directory.

```sh
python3 -m research.pilot_integrity
python3 -m unittest discover -s tests
python3 -m research.phase4_evaluation --out /tmp/radiology-phase4-replay
```

The replay reconstructs both pilot archives and validates the saved response and input hashes. The [local collector](../research/phase4_local.py) checks the pinned Ollama digest and skips existing tasks. Its fixed destination preserves the first responses. The offline evaluation makes no model calls.

## Remaining research work

The [reviewer instructions](../evaluation/phase4/reviewer_instructions.md) and [masked development packet](../results/radiology/phase4/replay/review_packet.json) support independent review. No reviewer responses have been collected. The coordinator key must remain separate. Establish inter-reviewer agreement before adjudication, add fresh disjoint histories and test minimal evidence requirements independently. A clinician must assess clinical appropriateness. Further work should distinguish concurrent and sequential reorders, test multi-exam resolution, and address compound claims in free text. No new paid evaluation has been authorized or initiated for Phase 4.
