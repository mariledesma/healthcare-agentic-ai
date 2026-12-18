# Phase 4e · Does a recorded decision have sufficient evidence at signoff?

Development research for IEEE ICHI 2027. All histories are synthetic. The [confirmatory protocol draft](../evaluation/phase4e/official_draft.md) lists the open decisions. **Keep the official evaluation sealed.**

## What the frozen architecture tests

The verifier checks event identity, report lineage, linked acquisition and review, current responsibility and the record available at each clinical signature. Three outcomes can disagree. A record can describe a closed case, fail to prove authority at the time of closure and still require human review. The controller has no execution capability. A correct rejection or referral alone cannot establish correct interpretation.

## New deterministic experiments

The [boundary experiment](../research/phase4e_boundary.py) was committed in `e5eb5fd` before execution. It moves each recorded dependency one second before, exactly to or one second after the applicable decision. Other controls remove prerequisites, alter patient or finding identity, change the signer or break a link. Both internal and external examination paths and a clinician's documented alternative resolution are represented. These are 93 related software probes derived from three histories. The provisional convention treats **every recorded chain element** as a prerequisite, with equality allowed. A rejected cross-patient input counts as unverified.

| Proof result | Frozen v6 | Ignoring recording delay |
|---|---:|---:|
| Valid proofs verified | 46/46 | 46/46 |
| Invalid proofs verified | 0/47 | 22/47 |
| Closed states released | 0/93 | 0/93 |

All 22 errors in the simplified comparator involved a dependency arriving one second late. None of the 93 final routes changed. The presence of mandatory review masks this difference. [Per-probe records](../results/radiology/phase4e/boundary.json) include the missing-at-signature witnesses.

### A counterexample to requiring every chain event

A separate [post hoc sensitivity analysis](../results/radiology/phase4e/optional.json) varied optional booking, administrative notes and citation coverage on two paths. Without booking, 2/2 proofs passed. With a timely booking cited, 2/2 passed. Omitting that booking citation yielded 0/2. With all events cited and the booking recorded after signoff, 0/2 passed, even though the same linked examinations and reviews were documented on time. All eight note controls passed. All 18 cases still went to review. Under a minimal-proof policy, a late optional booking may be irrelevant. That policy needs independent adjudication. The original labels and results stand. The suggested next experiment compares minimal sufficient proofs with whole-chain proofs on prospectively labeled paths, including conflicting optional information.

## Component effects on saved responses

The [local study](phase4d_generalization.md) uses 12 new paired templates. In the [older Pilot D comparison](pilot_d_comparison.md), the v6 verifier was developed with access to the cases. Its replay is retrospective. The columns below belong to different cohorts and cannot establish a model difference. Each entry reports exact route, followed by unsupported acceptance.

| Offline replay | MedGemma G01–24 | Sonnet PD01–20 |
|---|---:|---:|
| Raw | 8/24, 13/13 | 14/20, 0/10 |
| Citation presence | 8/24, 13/13 | 14/20, 0/10 |
| Full v6 | 21/24, 0/13 | 20/20, 0/10 |
| Instant recording | 20/24, 0/13 | 19/20, 0/10 |
| Omit target equality | 18/24, 3/13 | 18/20, 2/10 |
| Omit text verification | 17/24, 7/13 | 15/20, 5/10 |
| Replace review and clarification with rejection | 16/24, 0/13 | 14/20, 0/10 |
| Omit operation denial and decision confirmation | 19/24, 0/13 | 17/20, 0/10 |

The [implementation](../research/phase4e_analysis.py) removes narrow checks while preserving the other safeguards. In the target ablation the supplied citations must still be eligible and the recorded chain complete. Its evidence label can remain insufficient even when release is allowed. In the text ablation labels are unscored. Temporal removal changes recording time in verifier replay only. Raw proposals are fixed. The policy intervention concerns a simulated route only. Removing a verifier differs from reverting to the raw model. For example, blindly trusting state support without checking text allowed five unsupported Pilot D cases that raw Sonnet itself withheld.

**RQ1 and RQ3.** On Pilot D, Sonnet withheld 10/10 unsupported assertions even before governance. Exact evidence improved from 16/20 to 20/20, eligible retention from 5/7 to 7/7 and literal eligible rejection from 1/7 to 0/7. Review precision went from 3/7 to 4/4, recall from 3/4 to 4/4, F1 from 0.545 to 1.000 and burden from 7/20 to 4/20. Operation endorsement was 0/1 in both, rising to 1/1 when operation and decision policy were removed. The prior provisional audit credited 15/20 explanations and 13/20 joint successes. PD11 and PD17 correctly described a gap but marked it contradicted. No explanation was repaired during replay.

**RQ2 and RQ4.** On Pilot D both B1 and indexed Sonnet matched 18/20 states. Citation presence released 2/2 incorrect and 18/18 correct generated states. Full governance released 0/2 incorrect and 12/18 correct states. The six withheld correct labels include retired evidence, an unverified signer and mandatory confirmation. Fixed invalid transition acceptance remained 0/4 and premature closure 0/1 before and after. Dropping target equality allowed PD11 and PD15, including the premature closure. Raw-to-governed route gain was 30 percentage points (descriptive patient bootstrap 5 to 55). The gain is retrospective.

**RQ5.** On the same 15 complete Pilot D cases, raw to v6 route scores were 10/15 to 15/15 for Sonnet and 6/15 to 13/15 for MedGemma. Unsupported acceptances were 0/7 to 0/7 and 7/7 to 0/7 respectively. In the full scheduled cohort five local failures remain. Do not pool this comparison with the G cohort. [Case-level historical replay](../results/radiology/phase4e/historical.json) and [local ablations](../results/radiology/phase4e/local.json) retain the separate denominators.

## Prospective commercial design and efficiency

[Design commit](../evaluation/phase4e/design.json) `ac83373` predates requests. [Protocol](../evaluation/phase4e/protocol.md) and [collector](../research/phase4e_collect.py) separate 24 G scenarios from eight E challenges. Direct B2 and indexed B3 are independent generations. The bounded controller adds report and exam indexes. Both see the same eligible chart events. B4 and the full system replay saved outputs. The controller is limited to a single model call per arm. This design cannot demonstrate autonomous planning or a benefit from multi-step reasoning.

The [official model table](https://platform.claude.com/docs/en/models/overview) and [pricing](https://platform.claude.com/docs/en/about-claude/pricing) list `claude-sonnet-5-5` at $2/M input and $10/M output, with $1/M and $5/M for batch. Preserve Pilot D's standard latency measurement, low effort, between-tools setting without tool access and 512 output ceiling. Each count is checked before generation. Cache writes and reads are disabled. The shared instruction is short, while schema overhead and provider cache eligibility were not measured separately. No guaranteed savings are assumed. [Caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching) requires a qualifying prefix. [Batch submission](https://platform.claude.com/docs/en/build-with-claude/batch-processing) can take up to 24 hours and would preclude comparable individual request latency. Neither was used for this comparison. Keep future asynchronous experiments in a separate stratum.

Pilot C and D together have 70 settled receipts totaling $0.305394 and no open reservations. Use the stricter of the $3.70 incremental ceiling and $5 minus prior estimated usage and $1. Each of 64 new requests can reserve $0.01912 before submission, at most $1.22368 total. There is no retry pool. All subgroups share one serial ledger with fail-closed reservations. The underlying pilot ledger also enforces its existing $2 limit, above the entire locked request envelope. Unrelated account activity cannot be observed.

## Reproduction without inference

From the repository root in the project Python environment use fresh destinations. No model or key is required.

```sh
out="$(mktemp -d)"
python -m research.phase4e_collect
python -m research.phase4e_analysis --local-only --out "$out/local.json"
python -m research.phase4e_historical --out "$out/historical.json"
python -m research.phase4e_boundary --out "$out/boundary.json"
python -m research.phase4e_optional --out "$out/optional.json"
python -m unittest discover -s tests
```

## Does indexing or generation add value for state reconstruction?

The [two-arm replay](../results/radiology/phase4e/direct.json) uses both independent generations already paid for in Pilot C. We replayed their own exact state proposals and citations through v6. This is a new analysis of historical generations, with a different task contract from G and Pilot D. On 20 scenarios the latest-milestone rule matched 19. Sonnet B2 and B3 each got 17/20 states correct and missed the same three. Citation presence passed 3/3 incorrect per arm. v6 passed 0/3 and retained 14/17 correct per arm. MedGemma B2 and B3 each got 15/20 correct (19 valid each). v6 passed 0/4 incorrect per arm, retaining 10/15 correct direct and 12/15 indexed. Paired correct release increased by 10 percentage points for MedGemma (descriptive patient interval 0 to 25) and zero for Sonnet. No detected accuracy difference does not establish equivalence.

The [stronger rules-only control](../results/radiology/phase4e/state.json) reconstructs the documented state from visible events without the candidate or model. It matched 20/20 Pilot D and 24/24 G labels. This component shares the verifier's event semantics. Its perfect agreement on structured examples is a warning about synthetic benchmark alignment. There is no demonstrated need for an LLM to order these structured events. Evaluate the LLM on extraction, paraphrase, ambiguous evidence and attribution independently. Require a separate rule implementation and external labels before claiming superiority.

On the model's own generated proposals, removing target equality released 1/2 Sonnet errors in D (PD18), 2/4 MedGemma errors in D (PD11 and PD15), and 2/5 MedGemma errors in G (G13 and G19). Independent citation checks still blocked other errors. Ignoring recording delay released no additional wrong generated states and lost the correct G09 assertion by introducing a future amendment. Removing confirmation increased D Sonnet retention from 12/18 to 16/18 by bypassing four decisions requiring review. This is a policy violation under the study design.

## Planning estimates

The [cost projection](../results/radiology/phase4e/pilot_d_projection.json) uses Pilot D's observed 34,411 input and 4,641 output tokens over 20 requests ($0.0057616 each on average). A 64-call comparison at that mix would cost about $0.369 standard or $0.184 batch. For 50 independently authored patients, two variants and two arms, a single run projects $1.15 standard or $0.58 batch. Three runs project $3.46 or $1.73. For 100 patients and three runs the corresponding estimates are $6.91 and $3.46. These are sensitivity scenarios without retries, extra reasoning, cache charges or reviewer compensation. They do not specify an adequate sample size or authorize future spending. Projections are distinct from the reservation required for a particular run. At current limits, 600 synchronous attempts would require up to $11.472 reserved if submitted together. The existing eight reserve histories alone are inadequate for inference.

Additional offline entry points are `python -m research.phase4e_direct`, `python -m research.phase4e_state` and `python -m research.phase4e_cost`, each with `--out` and a new JSON path.

## Collection status and restart

At the December 18 checkpoint the Keychain helper exited without a credential and the runner had no environment key. The collector stopped before token counting. New paid requests 0/64, token counts 0 input, 0 output, 0 cache, 0 reasoning, USD 0 spent, no open reservations. All 64 remain unobserved. The user-reported account balance is about $4.70. The cumulative local estimate is $4.694606. The maximum-usage simulation uses a temporary directory and mocked transport. It is excluded from model results.

Once someone is present to allow the research credential in macOS Keychain, use only this checkout and only one collector. No key belongs in the command line. It checks each receipt, model identity, schema and nonexecuting replay before continuing. If a request is interrupted, reconcile its ledger entry before any restart. Do not delete the ledger. Inspect the offline preview first.

```sh
python -m research.phase4e_collect
PHASE4E=sonnet-370 python -m research.phase4e_collect --live
```

After a complete collection, run `python -m research.phase4e_analysis --out results/radiology/phase4e/comparison.json` and use `--completed-phase4e` with the state and cost scripts and fresh output paths. For a separately audited replay use the analysis script's `--audit` option with a JSON mapping from B2 and B3 to case IDs, each containing answer_sha256, grounded and reason. Never substitute fixture outputs or reuse another provider's judgments.

The full offline suite passed 219 tests, including a complete 64-task maximum-charge mock, receipt tampering checks and offline replay. The archived analyses reproduced byte for byte with alternate Python hash seeds.
