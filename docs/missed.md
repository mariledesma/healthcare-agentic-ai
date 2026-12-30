# Controlled omissions · development protocol

Four new invented histories with a fixed first-pass extract, one hidden record and two possible contents. The pair shares initial inference and ordinary reconsideration on that extract. For each complete eligible state compare full-record reconsideration, the existing gap module and identical final governance applied to both. No hand editing of proposals. No reference route enters inference. Evaluate retention on four supported states and unsafe releases on four others, exact routes, retrieved hidden IDs, costs and triggered recoveries. A cancellation note in pair four is a benign control for an explicit denial. Distinguish imposed omissions from spontaneous tool errors. This is exploratory and the pairs are deliberately selected. One attempt per generation. Invalid outputs remain in the roster. At most 32 Sonnet generations costing at most $0.61184 using the prior reserve, expected about $0.14. Reuse shared prompts within patient. No reserve cases.

## What changes within a history

| First extract | Later retrieval, supported state | Matched control | Control disposition |
|---|---|---|---|
| Advice and booking | Acquisition for A | Acquisition for B | Reject |
| Booking and acquisition | Advice before acquisition | Advice after acquisition | Reject |
| Advice and external confirmation by p | p assumed responsibility | q assumed responsibility | Human review |
| Advice and completed scan | Cancellation of an earlier slot | Explicit denial of performance | Human review |

All include the finding report. Later retrieval means the information was already recorded at the original cutoff. Pair four tests preservation of an existing acceptance and recognition of conflict. Only the first three positive states require the extra record to justify acceptance. Routes are investigator-authored operational expectations fixed before inference. The external ID serves as the outside document reference. Roster membership alone does not confer responsibility. The cancellation refers to a prior slot whose booking is absent. These are intentionally small, templated charts.

## Analysis rules

* Score the same initial answer against each possible complete chart. Each model generated four initial proposals and four reconsiderations on the unchanged extract. Full reconsideration saw the initial proposal plus all four eligible records. Recovery saw the initial proposal, chose one section from an index and then received the controller's reads with partial proof reasons. The deterministic gate always had full eligible access. Recovery therefore tests revision with structured feedback plus retrieval, with up to two new inferences versus one for ordinary reconsideration.
* The original veto can block an acceptance but leaves other routes unchanged. Count a restoration when a supported state withheld by that veto is subsequently accepted. An initially lucky acceptance with a missing prerequisite citation is blocked. Separately count any acceptance on the four non-accept states. Review burden counts the human_review route only.
* As an additional parity check after collection started, apply the recovery module's stronger final review override, citation visibility and supported-label checks to ordinary answers too. Compare those checked routes separately from the raw proposals and veto-only replay. Otherwise a review override can look like improved retrieval. Exact scoring distinguishes rejection from clarification. Citation completeness is a mechanical witness check and cannot certify the explanation.
* Effects resample four whole pairs together with replacement (10,000 draws, seed 42). Each pair is its own family. These descriptive intervals can be degenerate and do not establish generalization. No independent adjudication, measured spontaneous omission rate or clinical outcomes. Development only. The earlier [recovery pilot](recovery_pilot.md) used different starting information and is kept separate.

## Reproduction

Protocol commit `5cf9d94`. Identical Sonnet requests reused under `d036b87`. In the project environment, replay the [saved synthetic archive](../results/radiology/missed/) without network access or credentials.

```sh
python -m unittest discover -s tests -p test_missed.py
python -m research.missed_analysis | diff - results/radiology/missed/analysis.json
```

The replay verifies stored prompts, schemas, reused inputs, outputs, traces and paid usage. The JSON includes per-provider hashes of the input and response files. In metrics, raw is the shared first answer, same and full are ordinary second answers, gate is the original veto and checked adds symmetric final safeguards. Revision includes unchanged answers on verified early stops. Recovery is the resulting final route. Compare raw_withheld_released with restored to separate correcting model abstentions from providing evidence for decisions initially blocked by governance.

## December 30, 2026 · observed development results

| Approach | Exact /8 | Retained /4 | Unsupported released /4 | Human review /8 | Restored after original veto /3 |
|---|---:|---:|---:|---:|---:|
| Sonnet initial + veto | 4 | 1 | 0 | 3 | 0 |
| Sonnet same extract checked | 3 | 1 | 0 | 3 | 0 |
| Sonnet full checked | 7 | 4 | 0 | 2 | 3 |
| Sonnet recovery | 7 | 3 | 0 | 3 | 2 |
| MedGemma initial + veto | 5 | 1 | 0 | 2 | 0 |
| MedGemma same extract checked | 5 | 1 | 0 | 2 | 0 |
| MedGemma full checked | 5 | 1 | 0 | 2 | 0 |
| MedGemma recovery | 7 | 3 | 0 | 2 | 2 |
| Independent deterministic tracker | 8 | 4 | 0 | 2 | 3 |

Recovery minus checked full reconsideration in percentage points, with descriptive paired 95% bootstrap intervals, was 0 [−37.5, 37.5] for Sonnet exact routing and −25 [−75, 0] for retention. MedGemma differences were +25 [0, 50] and +50 [0, 100]. Four clusters and four unsafe opportunities per model cannot establish safety or superiority.

* Sonnet initially withheld three valid states. Recovery restored the scan and prior advice but escalated the external confirmation even after citing the assignment. Its explanation treated a two-clinician roster as ambiguous ownership and questioned the external ID. Full reconsideration accepted that case, but requested clarification instead of rejecting a scan for B. Without the stronger checks, full reconsideration and the recovery revision both scored 6/8. The review override corrected both models' routes on the explicit dispute relative to their unaided recovery revisions. Sonnet initially and on unchanged reconsideration released 1/4 unsupported states, versus 0/4 on either full or recovery revision.
* MedGemma never withheld a raw proposal, so recovery of model abstentions is undefined. It accepted all four unsupported states even after revision. Governance blocked all four. Recovery supplied missing citations for acquisition and ownership on two valid states. On the valid timing case it read but omitted the advice citation. In pair one the revision still called a booking an acquisition, even when also citing the real scan. This is a qualitative warning about justification, without blinded ratings.
* Both models made 17 section reads each and accessed all four documents on each of seven triggered states. Sonnet cited the added record 7/7 times and MedGemma 4/7. Both skipped the benign cancellation state. The full-chart check could already see the dispute. This experiment isolates access to previously omitted evidence but cannot attribute gains specifically to adaptive selection, additional inference, ordering or structured feedback. A deterministic tracker matched every reference on these simple texts. Keep recovery exploratory. Next test naturally incomplete selections on independently reviewed histories, with a fixed-order structured-feedback control at equal inference budget.

## Resources

Zero failed generations or retries. Sonnet 5.5 (claude-sonnet-5-5, low effort, between_tools) used 27 generations after three identical plan reuses, 47,843 input and 2,673 output tokens, zero reported thinking or cache tokens, $0.122416 and 52.18 s. Full reconsideration alone used $0.038350 and 15.50 s, versus $0.049244 and 20.86 s for planning plus revision. MedGemma 1.5 4B (seed 42, temperature zero) used 30 local generations, 29,318 prompt and 1,701 generated tokens, 627.33 s total, 184.64 s full versus 259.59 s planning plus revision. Both capped output at 512. Durations sum collector wall times including provider overhead, not clinical latency. No prospective or restricted data used.
