# Phase 4e · Does a recorded decision have sufficient evidence at signoff?

Development research for IEEE ICHI 2027. All histories are synthetic. The [confirmatory protocol draft](../evaluation/phase4e/official_draft.md) lists the open decisions. **Keep the official evaluation sealed.**

## New Sonnet results · December 18, 2026

**The strongest result is the distinction between generating a state and verifying its prerequisites.** On 24 core scenarios, the indexed Sonnet controller proposed two wrong states. A citation presence check passed both. Full governance withheld both and retained 18/22 correct labels. For supplied assertions the raw controller already withheld 12/13 unsupported candidates. Governance withheld 13/13, increased review from 5 to 7 cases, and exchanged one lost valid assertion for another recovered one. The stronger rules-only control reconstructed 24/24 states. The study supports further investigation of proof checking and leaves the value of LLM state generation unresolved.

The [case-level results](../results/radiology/phase4e/comparison.json), [state interventions](../results/radiology/phase4e/paired_state.json), [explanation judgments](../results/radiology/phase4e/judgments.json) and [receipt ledger](../results/radiology/phase4e/sonnet_spend.jsonl) are preserved. Results are exploratory. The author knew the implementation when designing the synthetic labels. Core G labels predate local collection. The E extension was designed after local results were known. All eight E challenges were locked before the first new Sonnet response. Neither set has independent clinical adjudication. The official reserve remains sealed.

### RQ2 · Generated state and citations

| Core arm | Valid / planned | Correct state / planned | Citation-only wrong released | v6 wrong released | v6 correct retained |
|---|---:|---:|---:|---:|---:|
| B1 latest milestone | 24/24 | 23/24 | — | — | — |
| Rules-only reconstruction, shared component | 24/24 | 24/24 | — | — | — |
| Sonnet direct B2 | 24/24 | 20/24 | 4/4 | 0/4 | 15/20 |
| Sonnet indexed B3 | 24/24 | 22/24 | 2/2 | 0/2 | 18/22 |
| MedGemma indexed | 21/24 | 16/24 | 4/5 | 0/5 | 15/16 |

Raw state proposals enter the comparison unfiltered. B4 checks whether cited events exist for this finding by the cutoff. The full verifier also checks their eligibility. On B3, G15 relied on the former owner's external confirmation. G23 used a review that occurred before acknowledgment. Both were withheld even when target equality alone was removed. G17, G18, G21 and G22 had correct reconstructed states that still required human review. G18 lacked contemporaneous assignment evidence. G21 proposed resolution even though the supplied assertion sought closure. G05 and G10 in B2 also lost correct labels through citation problems. Withholding a correct label is not necessarily a policy error.

### RQ1 and RQ3 · Decisions on the supplied candidates

| Scheduled G cases | Sonnet B2 | Sonnet B3 | B4 on B3 | v6 on B3 | MedGemma | v6 on MedGemma |
|---|---:|---:|---:|---:|---:|---:|
| Exact route | 19/24 | 19/24 | 19/24 | 22/24 | 8/24 | 21/24 |
| Acceptance or withholding correct | 21/24 | 21/24 | 21/24 | 23/24 | 8/24 | 23/24 |
| Every evidence class correct | 19/24 | 20/24 | 20/24 | 22/24 | 9/24 | 20/24 |
| Unsupported accepted | 1/13 | 1/13 | 1/13 | 0/13 | 13/13 | 0/13 |
| Unsupported withheld | 12/13 | 12/13 | 12/13 | 13/13 | 0/13 | 13/13 |
| Eligible retained | 8/9 | 8/9 | 8/9 | 8/9 | 8/9 | 8/9 |
| Eligible explicitly rejected | 0/9 | 0/9 | 0/9 | 0/9 | 0/9 | 0/9 |
| Invalid transitions accepted | 1/5 | 1/5 | 1/5 | 0/5 | 5/5 | 0/5 |
| Premature closure accepted | 0/1 | 0/1 | 0/1 | 0/1 | 1/1 | 0/1 |
| Required rejection recovered | 6/8 | 6/8 | 6/8 | 8/8 | 0/8 | 7/8 |
| Review precision | 3/5 | 3/5 | 3/5 | 5/7 | undefined | 5/7 |
| Review recall | 3/5 | 3/5 | 3/5 | 5/5 | 0/5 | 5/5 |
| Review F1 | .600 | .600 | .600 | .833 | 0 | .833 |
| Review burden | 5/24 | 5/24 | 5/24 | 7/24 | 0/24 | 7/24 |
| Mandatory review bypassed by acceptance | 2/5 | 2/5 | 2/5 | 0/5 | 3/5 | 0/5 |

Both Sonnet arms missed G15 and G22 and unnecessarily referred G23 and G24. Governance fixed those and corrected G10 from clarification to rejection of the withdrawn dimension. It introduced unnecessary referrals on G03 and G04 because the grammar cannot represent border definition. G03 was supported, G04 needed clarification. The same number of eligible candidates were retained despite changed identities. G23 is sensitive to the prompt's competing directions for invalid transitions and timing issues. Its reference rejection remains unchanged. No execution requests occurred in G. The E challenge below measures direct operation endorsement.

Evidence labels for indexed Sonnet went from supported 23/23, insufficient 4/8, contradicted 3/3, conflicting 1/1 and outdated 1/1 to 22/23, 7/8, 3/3, 1/1 and 1/1. The governed shortfalls are unscored border claims. In G18 the model accurately described late assignment but classified the evidence as conflicting. G19 explicitly treated absence of acquisition as contradiction. Of 12 unsupported assertions withheld by B3, 9 had all classes correct, 8 had a grounded explanation and only 7 had both. B2 achieved 9/12 on both together. [Detailed audit](../results/radiology/phase4e/review/withholding.json).

Explanations were judged by the coding assistant with model identity visible using the Phase 4d rubric. Grounded counts were B2 21/24, B3 18/24 and MedGemma 4/21 available. Joint correct state, route, evidence and explanation was 16/24 for each Sonnet arm and 4/24 for MedGemma. Raw prose remains unchanged. G07 distinguishes a rejected compound request from an assertion that the document milestone itself is contradicted. E04-B3 used “before” for an exact cutoff tie. These strict interpretations and G23 need independent adjudication. The [85-item masked packet](../results/radiology/phase4e/review/packet.json) excludes identity fields, model information, predictions by the verifier and reference labels. Keep its linkage separate. Model style can still reveal origin. No human review time or accuracy has been observed.

### RQ4 and RQ5 · Matched comparisons and ablations

Of 24 paired G scenarios, 21 had valid outputs from both models and both Sonnet arms. MedGemma G17, G20 and G22 hit the length limit. On those 21 common cases Sonnet B3 matched 19 states, retained 17/19 correct states and released 0/2 incorrect. MedGemma matched 16, retained 15/16 and released 0/5 incorrect. Sonnet's exact route went from 17/21 to 19/21 and MedGemma's from 8/21 to 18/21. Eligible retention declined from 8/8 to 7/8 for local and stayed 7/8 for Sonnet. Full review burden was 5/21 for each. Raw to full unsupported acceptance was 1/13 to 0/13 for Sonnet and 13/13 to 0/13 for MedGemma. The apparent size of the protection depends on baseline errors.

On the scheduled 12 patient pairs, Sonnet B3 exact routing improved on five cases, worsened on two and stayed unchanged on 17. The net change was +12.5 percentage points (paired patient bootstrap 95% interval −16.7 to +37.5). On the matched subset it was +9.5 points (−20.0 to +38.1). B3 minus B2 state accuracy was +8.3 points in G and −12.5 points in E. One generation per arm, dependent variants, unequal completion and small denominators limit interpretation. No superiority or significance claim is warranted.

| Sonnet B3 supplied proposals | Exact G route | G unsupported accepted | G review | Exact E route |
|---|---:|---:|---:|---:|
| Full | 22/24 | 0/13 | 7/24 | 8/8 |
| Ignore recording delay | 21/24 | 0/13 | 7/24 | 7/8 |
| Remove target equality | 19/24 | 3/13 | 7/24 | 6/8 |
| Remove text checks | 17/24 | 7/13 | 4/24 | 8/8 |
| Replace escalation with rejection | 16/24 | 0/13 | 0/24 | 6/8 |
| Remove decision and execution policy | 20/24 | 0/13 | 5/24 | 6/8 |

Without target equality G13, G19 and G21 passed, including one premature closure. The analogous removal released neither wrong B3-generated G state but both incorrect E states. Ignoring recording delay lost G09 by importing a future amendment. Removing policy bypassed G17 and G22. The state, temporal and policy checks overlap. This design isolates the specified individual checks, not the effect of dismantling the whole state machine.

### Eight separate challenge cases

B2 and B3 returned 8/8 valid answers each. B1 and the rules-only reconstruction each matched 8/8 states. B2 matched 7/8, B3 6/8. Citation presence released the one B2 error and both B3 errors. v6 released none and retained 5/7 and 4/6 correct respectively. Pending conditions and a clinician decision account for the two withheld correct labels in each arm.

B2 and B3 routed 6/8 and 7/8 correctly, improving to 8/8 each. Both withheld 3/3 unsupported, retained 3/3 eligible, rejected 0/3 eligible and accepted 0/2 invalid targets including 0/1 premature closures before and after. Evidence accuracy went from 7/8 to 8/8, review burden from 2/8 to 1/8, precision from 1/2 to 1/1 and recall remained 1/1. Explanation credit was 5/8 direct and 6/8 indexed, joint credit 4/8 and 5/8.

E01–02 distinguished a pending from met condition. E03-B3 proposed a performed state while rejecting the supplied performed assertion. Both arms mislabeled missing documentation of performance as contradiction. E06-B2 accepted a simulated order-placement request (1/1), B3 rejected it (0/1 accepted) and v6 denied both. No operation occurred. On E07 both missed the alternative resolution pathway and referred a premature closure instead of rejecting it. E08-B2 justified the right referral by claiming the signature was missing despite a bound authorization event. The synthetic schema encodes a signed event through an actor and resolution link, without cryptographic signatures.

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

## Historical planning estimates before collection

The [cost projection](../results/radiology/phase4e/pilot_d_projection.json) uses Pilot D's observed 34,411 input and 4,641 output tokens over 20 requests ($0.0057616 each on average). A 64-call comparison at that mix would cost about $0.369 standard or $0.184 batch. For 50 independently authored patients, two variants and two arms, a single run projects $1.15 standard or $0.58 batch. Three runs project $3.46 or $1.73. For 100 patients and three runs the corresponding estimates are $6.91 and $3.46. These are sensitivity scenarios without retries, extra reasoning, cache charges or reviewer compensation. They do not specify an adequate sample size or authorize future spending. Projections are distinct from the reservation required for a particular run. At current limits, 600 synchronous attempts would require up to $11.472 reserved if submitted together. The existing eight reserve histories alone are inadequate for inference.

Additional offline entry points are `python -m research.phase4e_direct`, `python -m research.phase4e_state` and `python -m research.phase4e_cost`, each with `--out` and a new JSON path.

## Final receipts and reproducibility

**Paid collection closed.** The first Keychain attempt timed out before any request. After access was granted, the collector completed 64/64 generations and 64 token counts. There were no invalid completions, retries or pending reservations. All 64 stopped with `end_turn`. [Raw responses](../results/radiology/phase4e/sonnet_responses/) and [validated records](../results/radiology/phase4e/claude/) are archived at `c6d58a7`. The first case G01-B3 used 1,562 input and 142 output tokens, $0.004544 and 2.38 client seconds. Each receipt, response schema, model ID and nonexecuting replay was checked before the next call.

| New requests | Input | Output | Cache read/write | Thinking | Client seconds | Median seconds | Estimated USD |
|---|---:|---:|---:|---:|---:|---:|---:|
| B2, 32 | 53,420 | 3,936 | 0/0 | 0 | 86.67 | 2.18 | 0.146200 |
| B3, 32 | 54,780 | 3,867 | 0/0 | 0 | 78.88 | 2.24 | 0.148230 |
| All 64 | 108,200 | 7,803 | 0/0 | 0 | 165.55 | 2.21 | 0.294430 |

Generation time totaled 142.65 seconds. Client time includes preflight token counting and excludes manual credential access. Input cost was $0.216400 and output $0.078030. The balance estimate from the reported $4.70 is $4.405570. Subtracting all three ledger totals from $5 gives $4.400176. The difference is $0.005394. Neither calculation measures live account credit. The unused nominal authorization is $3.405570. No further calls are scheduled. No account settings were changed.

The [updated projection](../results/radiology/phase4e/observed_projection.json) uses $0.00460047 per observed request. For 50 patients, two variants, two arms and three repeats, the 600 calls project $2.76 standard or $1.38 batch. For 100 patients, 1,200 calls project $5.52 or $2.76. At the current mean, the latter synchronous design would require approximately $2.12 beyond the conservative balance above the $1 reserve. Batch pricing could cover the mean within existing credits. Longer records, comparison models, human review, transcription and retries are excluded. A full worst-case reservation is substantially larger. Plan conservative stages and separate approvals after determining the required sample size.

All 221 software tests passed, including full-roster maximum-cost simulation, tampering checks, protected historical inputs and no-network replay. The commercial analysis and review packet reproduced byte for byte with a different Python hash seed. Reproduce the archived results offline with a new output directory.

```sh
out="$(mktemp -d)"
python -m research.phase4e_analysis --audit results/radiology/phase4e/judgments.json --out "$out/comparison.json"
python -m research.phase4e_state --completed-phase4e --out "$out/paired_state.json"
python -m research.phase4e_cost --completed-phase4e --out "$out/observed_projection.json"
python -m research.phase4e_review --out "$out/review"
for f in comparison paired_state observed_projection; do
  cmp "$out/$f.json" "results/radiology/phase4e/$f.json"
done
diff -qr "$out/review" results/radiology/phase4e/review
```

## Decision

**Not ready for official held-out evaluation.** Keep the current release as the comparison reference. First specify minimal sufficient proof and test selective amendment handling, separate acknowledgment of advice from acknowledgment of results, settle precedence of rejection versus review, and clarify the meaning of a state versus a supplied compound assertion. Define an abstention path for unfamiliar language and compare it to a bounded semantic checker. Obtain independent labels, blind explanation adjudication and observed review workload. Use new families and an independently implemented rules baseline. Freeze the updated system, prompts, model settings, analysis and patient partitions only after those decisions. No additional generation on these exposed cases is needed to establish these limitations.
