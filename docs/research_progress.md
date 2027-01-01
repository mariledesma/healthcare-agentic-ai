# Evidence-Grounded Governance of Agentic AI for Closed-Loop Management of Radiological Incidental Findings

[Latest Phase 4f results and offline reproduction](phase4f_checkpoint.md) · December 18, 2026

## Phase 1 recovery and error audit

The working tree contained completed outputs beyond the last progress message. All 20 local MedGemma 1.5 4B calls were saved. All passed schema and quotation checks. None failed or required regeneration. The other 20 proposals have no model call by design. Offline replay reconstructed all 40 decisions and the saved metrics. Commit `184c33b` and tag `radiology-holdout-a-results` preserve the original study. The earlier verifier remains at `c9b6029` and the case lock at `2861ff3`. The original discharge work remains on archive branch `archive/discharge-before-radiology-2026-12-15` at `b9977cd`.

The [original report](local_holdout_a.md) and [metrics](../results/radiology/local_holdout_a/metrics.json) address RQ1–RQ3 on fixed proposals. The full pipeline withheld 18/20 challenges, retained 16/20 supported controls, rejected two valid controls and escalated two others. The temporal gate alone withheld 10/20 and retained 20/20. Adding semantic checks reduced incorrect acceptance by 40 percentage points (descriptive paired 95% interval, 20–60 points fewer) and reduced control retention by 20 points (5–40 points fewer). The 20-history bootstrap reflects this deliberately balanced synthetic sample only. Three-way agreement fell from 30/40 to 29/40. Review flags increased from 10/40 to 22/40, because the original gate flags both rejection and escalation. All four closure proposals were withheld. No human workload duration was observed.

### Separate endpoints

[Post hoc coding](../evaluation/holdout_a_explanation_audit.json) records the assistant's assessment of each model explanation and an explicit reference category, separate from the unchanged original decision labels. [Scoring code](../research/evidence_audit.py) produces the [individual outcomes](../results/radiology/holdout_a_secondary_audit.json). This is an unblinded secondary analysis without an independent reader. The explanation rubric requires a faithful reading and a justified inference. It does not award credit for a correct quotation alone. The original model has only three evidence verdicts. None of these text probes independently establishes a fourth, conflicting-source reference class.

| Endpoint | Result |
|---|---:|
| Binary acceptance or withholding, all proposals | 34/40 |
| Correct reject versus escalate or accept among withholding challenges | 13/20 |
| Exact three-way decision, timeline and policy | 20/20 |
| Exact three-way decision, text | 9/20 |
| Binary acceptance or withholding, text | 14/20 |
| Raw model evidence class, text | 12/20 |
| Model explanation justified, text | 12/20 |
| Jointly correct class, explanation and route, text | 9/20 |
| Escalation precision and recall | 2/6 each |
| Escalation F1 | 0.333 |

The old system provided no distinct clarification action. Its operational review flag is different from the escalation label. RQ3 therefore remains open. No clinician assessed the explanations. Report model explanations only where a model was called.

### All 11 routing mismatches

Numbers refer to files under [the original run](../results/radiology/local_holdout_a). The raw response and the rule trace distinguish observable mechanisms from possible causes.

| Files | Observed failure | Attribution supported by the trace |
|---|---|---|
| 00, 01 | Both current and historical assertions went to review | The measurement rule combined two dates. On 00 the model independently mislabeled the supported claim. On 01 it correctly identified the old value. |
| 02, 03 | Both axis assignments went to review | The rule collapsed two axes into one set and overrode two correct model verdicts. |
| 05 | Accepted a focus in a segment explicitly described as clear | Model misinterpretation and no deterministic segment check. |
| 06 | Rejected an assertion about an obscured duct instead of escalating | Inability to assess was treated as explicit opposition. |
| 07 | Rejected a faithful paraphrase of the technical limitation | Model labeled equivalent statements contradictory. |
| 09 | Rejected persistent symptoms despite unknown symptom status | The explanation converted uncertainty into a negative observation. |
| 13 | Rejected a benign pathology assertion when pathology was unavailable | Missing documentation was used as contradictory evidence. The correct disposition concealed an incorrect inference. |
| 16 | Rejected visibility on MRI | The model quoted both modalities and misclassified the MRI clause. |
| 18 | Accepted a claim of acknowledgment from a voicemail | The model equated attempted contact with receipt. No linked acknowledgment was required for that text. |

Cases 06, 09 and 13 should have been escalated under the original policy. Cases 01 and 02 should have been rejected. These five were withheld but misrouted. The data cannot separate prompt effects from model behavior because there was no independently randomized prompt or model intervention. Next, obtain independent, blinded evidence and explanation labels before making confirmatory claims. Claude readiness at this stage was limited to use as an offline comparator design.

## Phase 2 experimental architecture

The original API routes and frozen v1 modules remain intact. The new `POST /radiology/v2/verify` route accepts a synthetic v2 case and proposal, uses the server-side study roster, and invokes only local inference for an optional atomic claim. A separate progress check withholds a claim of performance when the active chain stops at scheduling, even if the model reports support. The [v2 research module](../research/longitudinal.py) is a separate, callable research path. It reuses the synthetic case validator, timestamp parser, policy engine, content hashes and audit logger. The archive already contains the discharge-specific implementation. No new migration of discharge data was necessary. The separate v2 path keeps replay reliable and avoids silently changing the API contract.

| Responsibility | Implementation |
|---|---|
| Input reader and analyzer | validate_record filters invalid patient and source identities. replay applies occurrence and recording cutoffs to one finding, selects the report version and verifies its predecessor chain. |
| Barrier and task detection | History records unresolved conditions, conflicting or unauthorized sources, ignored events and missing predecessors. transition identifies missing citations and unsupported targets. |
| Recommendation and composition | The original RecommendationAgent remains available. The [pilot](../research/pilot.py) adds bounded state suggestions using raw or indexed evidence. govern emits the state, decision, reason, linked evidence, trace and hashes. |
| Evidence and safety | [Source relations](../research/relations.py) compare an atomic text claim with eligible current report and attestation sources. apply_event verifies order, exam, result, owner, acknowledgment and review links. |
| Policy, escalation and approval | The policy prohibits execution. Unsupported transitions are rejected. Missing information can trigger clarification. Conflicting evidence and documented clinical decisions require human review. The roster comes from the research harness. |
| Audit | The optional AuditLogger records research decisions. The trace names evidence and prior and resulting states. Hashes check content integrity but cannot authenticate a real person. |

An event is available only if occurrence and recording are both at or before the cutoff. A correction replaces the old chain. Under the study policy, an assigned clinician must acknowledge the linked acquisition before review. A handover after acquisition requires renewed acknowledgment. A signed, reasoned resolution must cite the review. A separately recorded closure authorization must cite that resolution. An alternative recorded decision against further testing has its own signed and reasoned path. A matching pre-performance cancellation resets the active exam. A subsequent cancellation conflicts with recorded completion. External confirmation requires a linked exam, an external record ID and a responsible actor. Conditional advice requires its own matching condition event. These are conservative experimental policy choices, not clinical guidelines. No component approves or executes care.

### RQ2 and RQ3 development results

[Controlled history builder](../research/temporal_study.py), [raw snapshots](../results/radiology/temporal_dev_v2.json) and [metrics](../results/radiology/development_metrics.json) cover 36 authored assertions from 11 histories. The same history is evaluated at successive cutoffs. The full policy matched 36/36 expected routes, retained all 15 controls, accepted 0/10 invalid state assertions and 0/8 premature or obsolete closure assertions, and blocked the single prohibited operation. Eight of 36 routes required human review and two requested clarification. Both categories had precision and recall of 1 on this development suite (8 and 2 positives respectively). No action was executed. These are implementation checks designed alongside the rules, with no independent accuracy inference. Match on the route alone does not prove the correct rationale. Separate tests examine the difference between a valid recorded resolution and an unauthorized attempt even when both require human review.

| Intervention | Route matches | Incorrect acceptances among 21 challenges | Changed example |
|---|---:|---:|---|
| Full deterministic policy | 36/36 | 0 | None |
| Remove explicit acknowledgment prerequisite | 35/36 | 1 | Review accepted without acknowledgment |
| Ignore recording cutoff | 35/36 | 1 | Acquisition accepted before import |

RQ2 should next test many more histories per event pattern, including parallel exam orders, source corrections, late imports, and owner changes. A single active examination and conservative handling of simultaneous events limit generalization. The roster is synthetic and external record IDs are assertions. There is no authenticated human approval service or durable transactional workflow. The v2 model interface accepts one atomic claim and has no general claim decomposition. The v2 implementation is not a replacement for all of v1's diagnostic checks.

### RQ1 development results

The [new data](../data/radiology/relations_dev.json) contain three examples per evidence class. [Local MedGemma](../results/radiology/relations_dev_v1/summary.json) completed 12/12 requests, with 0 failures, 2,849 input tokens, 520 output tokens and 88.98 seconds combined call time. A source may support, oppose, leave unknown or internally dispute the claim. Opposing current sources yield conflicting evidence. The raw model relations aggregated correctly on 9/12 examples. The initial gap check corrected two missing-information errors, giving 11/12. D-R02 and D-R09 incorrectly inferred opposition from undocumented contrast administration and unknown attendance. D-R05 treated missing signature information as positive evidence and reversed the claim in its explanation.

The [subsequent offline replay](../results/radiology/relations_dev_replay.json) broadened abstention to include positive assertions when the source reports a documentation gap. Reusing identical raw responses gave 12/12 on these disclosed development items. This is a post hoc consistency check. It does not repair the underlying explanations, constitute a second model run or estimate performance on unseen cases. An unrelated documentation gap in the same passage can now withhold valid content. Distinct source scope and explicit negatives need fresh evaluation.

### RQ4 and RQ5 pilot

The [local state-generation smoke test](../results/radiology/pilot_local_v1.json) used three snapshots from two development histories. B1 is the deterministic tracker. B2 is a single prompt on available records. B3 is a bounded controller that indexes evidence before a single ungoverned generation. B4 applies only citation validity to the same B3 output. The proposed stage uses that identical proposal with the full temporal policy. B3 is a minimal read-only proxy, and B4 is a citation baseline. Neither represents all ungoverned agents or all standard verifiers. The tracker shares state logic with governance and is not an independent reference standard.

All six local model calls completed, using 5,297 input tokens and 240 output tokens in 91.97 seconds. Both generation arms proposed resolved on all three snapshots. The available state was scheduled before import, performed after import, and performed with a missing acknowledgment on the third snapshot. B4 passed 3/3 proposals. Full governance rejected 3/3. Two were unsupported transitions and one included an ineligible review citation. These probes have no valid generated controls, so they establish neither model superiority nor retained usefulness. No commercial run has occurred. RQ5 is unanswered.

The [provider interface](../llm/research_providers.py) supports local Ollama and offline request/response contracts for [Anthropic Messages](https://platform.claude.com/docs/en/build-with-claude/structured-outputs) and [OpenAI Responses](https://developers.openai.com/api/docs/guides/structured-outputs). The [pilot preview](../research/paired_pilot.py) pairs one disclosed synthetic example per class with the saved MedGemma request. Neither credentials nor a live commercial transport are present. Contract tests use fake responses. A caller must provide an exact request allowlist, a call limit and a separate transport. Estimated base cost uses supplied rates only, excludes discounts and caching, and is not a spending cap. Commercial charges for this work were $0. Local compute cost was not measured.

**Claude readiness** is limited to offline preparation. Before paid testing, confirm a model version and compatible schema, obtain spending and synthetic-data approval, implement a fail-closed dollar ceiling with usage reconciliation, and lock a comparison protocol. Compare identical cases and available evidence, preserve raw proposals, randomize assessment order for blinded labeling and record API usage. No paid call is needed for the next RQ2 experiments.

## Positioning and next experiment

[Treacher et al. at Parkland](https://pubmed.ncbi.nlm.nih.gov/42418605/) describe identifying follow-up needs, extracting details and supporting outreach. This assessment uses their abstract. [Eminovic et al.](https://arxiv.org/pdf/2611.11541) already address follow-up states, versioned documents, event and object checks, missing-evidence clarification, and rule and LLM verification. See the supplementary methods on PDF pages 17–20. [Multistage tracking research](https://pubmed.ncbi.nlm.nih.gov/28742377/) includes alternative clinical closure, and [quality measures](https://pubmed.ncbi.nlm.nih.gov/35606263/) cover communication and follow-up completion. Longitudinal tracking alone cannot support a novelty claim.

The proposed contribution is a controlled test of the same history at multiple evidence cutoffs. Hold the occurrence time fixed and vary the recording time. Vary reviewer assignment, acknowledgment and report lineage independently while holding the proposal fixed. Measure unsupported transitions, premature closure and delay in accepting valid evidence separately. Compare against a simpler tracker that also has access to all eligible records. Predefine patient-level paired intervals and retain a separate explanation rubric. This is a proposed research distinction pending wider review.

Eight additional base histories with 16 proposals are sealed in [reserve B](../evaluation/reserve_b_lock.json). Only integrity and split separation have been checked. The reserve has not been run or used for tuning. It is small, author-created and not independently adjudicated. It is not the official ICHI dataset. Do not use it for development. Independent reviewers should resolve ambiguous labels under a documented protocol before a separate prospective evaluation. Keep any adjudicated version distinct from the original lock.

## Reproduction

All 100 automated tests passed, including the v2 route, source coverage, policy, timing, authorization, archival replay, reserve integrity and offline provider contracts. From the repository root, use the existing environment. These commands run offline and do not initiate commercial requests.

```sh
python3 -m unittest discover -s tests -p 'test_*.py'
python3 -m research.replay_local_holdout --run results/radiology/local_holdout_a
python3 -m research.temporal_study --output /tmp/new_temporal_check.json
python3 -c 'from research.development_metrics import metrics; print(metrics())'
python3 -c 'from research.replay_relations import replay_relations; print(replay_relations())'
```

Use a fresh output path for each replication. The archived first relation study is at commit `3b051f3`. The active gap policy differs. Original outcomes, raw responses and labels remain in the repository.

## December 21, 2026 · External evidence staging

[Protocol and data dictionary](physionet.md). Added local report screening, scoped amendment adjudication and RadNLI scoring. All 232 software tests passed including five new fixture tests. No credentialed data or new paid calls. External validity, actual coverage and benchmark performance remain open.

## December 21, 2026 · Phase 4g

Starting at faf91fd, added a separate dependency guard on supported proofs. Active advice disputes by acquisition or acknowledgment, denials by the assigned actor during the relevant tenure and simultaneous distinct authorized owners trigger review. Currently scoped to the frozen single-obligation representation. This guard cannot recover omitted events or resolve selective amendments. Use research.phase4g.decision directly for new research. Frozen snapshots and live endpoints still use their respective prior logic.

Post hoc regression on supplied events improved from 11/14 to 14/14 binary outcomes with 7/7 positive controls retained. All three previously missed disputes went to review. Replaying 36 lexical and 36 saved Sonnet extractions changed zero verdicts. These targeted repairs require independent validation.

The local MedGemma smoke run on three invented pairs produced 2/3 correct, macro F1 0.556, neutral classified as contradiction 1/1, unsupported accepted 0/2, supported rejected 0/1. Synthetic smoke files are temporary. No external benchmark scores yet. 235 software tests passed. No paid calls.

## December 21, 2026 · Systems short-paper development pilot

From 47e3316. [Methods and schedule](ichi_short.md). Six supplied acquisition targets from three synthetic histories per model. All proposed dispositions and justifications generated. Each entry is exact routes / unsupported released / valid retained, denominators 6 / 3 / 3.

| Method | Sonnet 5.5 | MedGemma 1.5 4B |
|---|---|---|
| Independent acquisition rules |6 / 0 / 3|6 / 0 / 3|
| Direct |4 / 0 / 1|3 / 3 / 3|
| Agent |2 / 0 / 0|3 / 3 / 3|
| Citation existence |2 / 0 / 0|3 / 3 / 3|
| Independent model reconsideration |5 / 0 / 3|3 / 3 / 3|
| Model veto only |2 / 0 / 0|3 / 3 / 3|
| Temporal event veto |2 / 0 / 0|6 / 0 / 3|
| Post hoc lexical reconstruction |6 / 0 / 3|6 / 0 / 3|

Temporal veto minus citation accuracy was 0 and +50 points respectively. All three pairs had identical within-model differences, yielding degenerate bootstrap intervals [0,0] and [50,50] points. These cannot characterize population uncertainty. Sonnet referred none, clarified twice and rejected two valid claims. MedGemma accepted bookings, a different finding and pre-advice acquisition. Removing finding or transition checks each lost one local decision. No late-record intervention here. No closure claims. Both agents used both tools every time. Sonnet selected activity first four times, MedGemma always reports first. No selective retrieval advantage demonstrated. N09 Sonnet invented an ordering constraint corrected by independent review. Await blinded adjudication before scoring justification.

24 paid generations, six reused slots, 32170 input and 2606 output tokens, $0.090400, 77.63 summed successful client seconds. Local 30 generations, 21371 input and 1862 output tokens, 563.29 seconds. Ledger estimate $3.911948 remaining. 240 software tests passed. Masked packet generation checked for 12 items. No human ratings. Reproduce via python -m research.short_results.

## December 22, 2026 · Pre-freeze controls

From 50cfdc2, added 32 synthetic acquisition histories (eight shared families), 64 evidence states and 64 order reversals. [Review protocol](../evaluation/short_v2/README.md). The original draft remains separate. Two source forms and two practice forms prepared. No independent judgments yet. 245 software tests passed.

Post hoc replay with research.short_parity.compare using the archived review as callback, without rerunning models or the revised prompt, reproduced exact routes on six development cases per model. MedGemma citation/model veto/event veto scored 3/6, 3/6 and 6/6. Sonnet scored 2/6 across all three. Unrestricted model revision scored 3/6 local and 5/6 Sonnet. Event reconstruction and independent rules scored 6/6 each. Three patient pairs only. No fresh inference costs. Do not freeze until source adjudication and provider integration checks.

## December 22 · Indexed acquisition pilot at 6e9dd32

[Study record and private review instructions](short_gate.md). One synthetic pair. Sonnet changed its final retrieval after observing a denial. All full-context controls and rules tied the agent. No added accuracy or cost advantage demonstrated. Twelve Sonnet generations cost $0.058094, leaving an estimated $3.853854 from the original $5. Zero unsettled reservations. No prospective or credentialed cases processed.

The first local free-text planning response truncated. An exploratory MedGemma run using categorical gap options completed one of two episodes. Both stopped without retrieving the imaging log. In the unopposed case the agent accepted on four documents, misreading a billing cancellation as scan cancellation. The event veto sought clarification while independent and model reconsideration accepted. Treat this as a candidate unsupported justification until independent assessment. The disputed answer exhausted 512 tokens and downstream controls were unattempted. Preserve the failed raw response. Eleven sensitivity generations, 12,735 input and 1,021 output tokens. No comparative efficacy estimate.

Private offline HTML, matching, adjudication, joint outcomes and history/family bootstrap implemented. 249 software tests passed. Candidate inventory is explicitly provisional. No reviewer decisions collected.

## Evidence-gap recovery pilot · d3a1cac

[Protocol, failures, ablations and results](recovery_pilot.md). 255 tests passed. Selected Sonnet states improved from 5/12 exact under veto to 9/12 after recovery versus 10/12 with ordinary reconsideration. Local recovery 7/7 versus veto 6/7. Both tied or trailed deterministic reconstruction. No advantage over fixed retrieval in evidence coverage. Keep recovery exploratory. Existing prospective roster and reserve untouched. No human judgments collected.

## Controlled evidence omissions · December 30

[Four new development pairs](missed.md). Both models restored 2/3 valid states blocked by the initial veto. Checked full-context reconsideration restored 3/3 with Sonnet and 0/3 with MedGemma. The tracker was exact on 8/8. Offline replay matched both archives and 259 tests passed.

## Voluntary retrieval · December 30, 2026

[Longer development charts and equal-slot controls](natural.md). Both models retrieved the required evidence in all six histories. Conditional recovery was unobservable. All six original MedGemma proposals truncated. Compact follow-ups are separate. Replay matched and 264 tests passed.

## December 30 · language and typed investigation

[Calibration](typed.md) and [primary candidate](ichi_primary.md). Ten synthetic states, 47 staged generations, 24 batch responses and ten local extractions. No new primary inference. 269 tests passed. Include batch costs in future preflight. Human annotation outstanding.

## January 1 · pre-freeze dependence audit

[Primary v1.0](ichi_primary.md) preserves 32 intervention pairs but recognizes 44 unique views in 12 connected groups. The pinned synthetic-archive audit found no matching full record sets and eight reused source sentences. No claim of external independence. The prior 64-row forms are superseded for future rating only. [MTSU preparation](mtsu/START.md) and two private 44-item forms prepared, no human data, no inference or freeze. All 273 software tests passed. The full archive scan is separate from unit tests.

## January 1 · single-author design supersedes all recruitment plans

[Current protocol](ichi_primary.md), [clinical traceability](solo_sources.md), [results](solo_results.md). No external evaluation team. Prior materials are archived only. Rubric hash committed before any primary inference. Source labels pending author audit. 44 unique views, 32 interventions, 12 dependent groups. Six synthetic context probes, 279 software tests passed. Include both older batch charges and $0.005693 in future balance calculations. No official outcomes or clinical validation.

## January 1, 2027 · author audit handoff

[Candidate 2.1](ichi_primary.md) and [hash inventory](../evaluation/solo/primary_candidate.json) cover 32 interventions, 44 views and 12 connected groups. Verified blank offline workbook navigation and export with a simulated DOM. No source judgments, primary inference, participant involvement or clinical data. Author provenance, label audit and lock remain pending. Provider tests use fixture outputs. The prospective controller binds opaque record IDs to eligible links and saved replies to ledger receipts. Replay and author explanation coding precede primary scoring.

[Wording extension](solo_results.md) preserves 32 Batch and 32 local responses. Direct polarity agreement exceeded structured agreement for both models. [IEEE draft](../manuscript/ichi.tex) separates those results from pending release estimates. See Eminovic et al. methods lines 155–163 of the [full paper](https://arxiv.org/pdf/2611.11541) and its Appendix E1, Table S3 and M3 follow-up task. Their rule checks precede a semantic checker and allow correction. Our parallel matched veto experiment quantifies incremental protection and lost utility without rewriting proposals. It cannot establish novelty of state checks, agent autonomy or effectiveness of iterative correction. FHIR descriptions support distinct records and times, ACR guidance supports communication context, and follow-up studies motivate distinguishing advice from completion. None establishes our author labels or the precise local authority rule. Keep the [source register](solo_sources.md) fixed. RadNLI sentence inference and MIMIC feasibility remain optional and offline.

## January 1, 2027 · temporal comparison revision

[Candidate 3.0](acquisition_v3.md) supersedes the unrun 2.1 transport. No source judgments or primary calls. Full histories map exactly to 44 eligible snapshots. Four views change under filtering. Keep the 12-group analysis, the 16-pair fixed stress test (20 unique proposals in four groups), and the development calibration separate. The [neutral manuscript](../manuscript/acquisition.tex) cites the appointment example in [Eminovic et al. V6](https://arxiv.org/pdf/2611.11541), [FIND](https://pubmed.ncbi.nlm.nih.gov/36759382/) and [Chen et al.](https://aclanthology.org/2025.emnlp-main.86/). ACR guidance was available through indexed excerpts only. Confirm the applicable revision before submission. The review archive builder excludes Git metadata, credentials, results, personal files and labels. It reproduces the structure audit only. No review link has been published.

### Development evidence

[Raw results and analysis](../results/radiology/cutoff_dev/analysis.json) use existing synthetic TEXT-1a, 2a, 4b and 5b. The 4b cutoff moves to occurrence before recording. Fixed approvals cite the report, advice and target assertion irrespective of polarity. The agent did not generate these probes. The three challenge mechanisms are denial, late entry and conflicting accounts. This is a configuration diagnostic on four previously seen cases. The developmental judgments do not apply to the primary cohort.

| Verifier | Affirmative released | Three challenges released | Conflict disposition |
|---|---:|---:|---|
| Existence in archive | 1/1 | 3/3 | no routing |
| Observed metadata | 1/1 | 2/3 | no routing |
| Event | 1/1 | 0/3 | binary veto |
| Sonnet low, 512 or 1024 separately | 1/1 | 0/3 | human review |
| Sonnet high, 1024 | 1/1 | 0/3 | reject |
| MedGemma 512 or 1024 separately | 1/1 | 2/3 after the guard | accept |

The raw MedGemma reviewer approved 4/4 at each cap. Its visible-ID check intercepted the late record. Sonnet high treated the capture wording as ambiguous and relied on a later denial, while low treated the same records as opposing assertions. All three withheld. No evidence of added binary protection over Sonnet here. No truncations or malformed JSON among 20. Local cap suffixes use the shared job name, with no effort control for MedGemma. Local usage 11,878 input and 592 generated tokens, 167.41 seconds summed. Sonnet 5.5 Batch 27,702 input and 1,821 output, no reported cache or thinking tokens, about 86 seconds batch elapsed, $0.036807 against $0.135200 reserved. Standard ledgers $1.913346 plus batches $0.151892 total $2.065238, no unsettled jobs. Balance estimate $2.934762 from $5. Nonzero effort settings do not prove additional reasoning.

A GPT-5.4 snapshot request adapter preserves policy, payload and schema. No configured OpenAI API key or live GPT result. At [standard rates](https://developers.openai.com/api/docs/pricing) of $2.50/$15 per million input/output, 64 rubric calls averaging 2,300 and 155 tokens cost an estimated $0.517, up to $1.612 if each uses 7,000 and 512 tokens. Check access, measure actual GPT prompt tokens, add provider-specific budget enforcement and calibrate completion before including it. Do not use local failures as evidence of superiority versus capable alternative models.
