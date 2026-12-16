# MedGemma pilot C and Claude readiness

**16 December 2026 · Synthetic research · Exploratory analysis**

## Main finding

Among 19 returned state proposals, an availability-only citation check passed all four incorrect states. Temporal and policy verification passed none and accepted 12 of 15 correct state labels. PC08 cited a superseded report. PC19 and PC20 described documented clinical decisions requiring human confirmation. These three withheld states show why a state label, its evidence and permission to act require separate endpoints. No clinical action was executed.

A simple deterministic latest-milestone tracker already identified 19/20 states. Its only error was accepting a review by a previous owner after a handover. The strongest question for the next study is where dependency and authorization checks add value beyond this strong baseline, and how often they unnecessarily delay a supported proposal.

## What changed

The [pre-pilot report](research_progress.md) and tag `radiology-pre-pilot-v2` preserve the existing architecture and results. The earlier discharge implementation remains archived at `b9977cd`. The active Python tree contains discharge references only in historical comments and a regression test for removed routes. The [original holdout](local_holdout_a.md) reproduced all 40 decisions offline, including the 20 recorded model calls. Its 34/40 disposition matches, 29/40 route matches and 9/20 joint text successes remain a separate experiment. No historic experiment was rerun against a paid model.

* [Patient verification](../research/governance_c.py) reuses the [event replay](../research/longitudinal.py), current-source interpretation and execution ban. It adds explicit supersession of recommendations within a report, competing-advice handling, a fifth evidence category and multiple finding-scoped proposals per patient. [The API](../api/main.py) adds `POST /radiology/v3/verify-patient` with a synthetic case and proposal list, local interpretation, server-side roster and a logged decision trace. Existing one-finding interfaces remain available.
* [Scenario data](../data/radiology/pilot_c.json), [partition manifest](../evaluation/pilot_c/partitions.json), [prompt](../prompts/pilot_c.txt), [input lock](../evaluation/pilot_c/lock.json) and [analysis lock](../evaluation/pilot_c/analysis_lock.json) distinguish prospectively fixed inputs from exploratory analysis. The reserve remains unused. The 49 development or disclosed IDs include text probes, so they should not be described as 49 independently sampled patients.
* [Collection](../research/run_pilot_c.py), [portable runner](../research/portable_pilot.py), [transport](../llm/pilot_transport.py), [scorer](../research/score_pilot_c.py) and [comparison](../research/compare_pilot_c.py) implement provider-neutral inputs, model identity checks, response caching, capped attempts, cost estimates, commercial usage reconciliation, patient-paired comparisons and masked review packets.
* [Regression tests](../tests/test_pilot_c.py) bring the full offline suite from 100 to **121 passing tests**. These cover deterministic software, recorded inference replay and mock commercial contracts, including a first-task pause, resume, retry, missing usage and tamper checks. No commercial model was tested live. Software test counts are separate from the experiment.

The [operating protocol](pilot_c_protocol.md) defines every metric, model setting, ablation, limitation, approval gate and reproduction command.

## Actual MedGemma run

[All attempts and responses](../results/radiology/pilot_c/local) are preserved with [case-level scores](../results/radiology/pilot_c/local_metrics.json). MedGemma 1.5 4B ran through Ollama with the recorded digest, temperature 0, seed 42 and 512 output tokens. The new workflow used 20 scenarios from ten paired synthetic histories. Fifty scheduled tasks produced 48 valid final responses and two terminal failures. Five of 53 attempts hit the output limit. There were no additional schema failures, no missing token counts and no commercial charges. Local electricity and hardware costs were not measured.

| Arm | Valid tasks | Attempts | Input tokens | Output tokens | Summed client seconds |
|---|---:|---:|---:|---:|---:|
| B2 single prompt | 19/20 | 21 | 19,389 | 2,384 | 498.27 |
| B3 indexed controller | 19/20 | 22 | 21,027 | 2,849 | 406.18 |
| Source checker | 10/10 | 10 | 2,372 | 356 | 65.96 |
| Total | 48/50 | 53 | 42,788 | 5,589 | 970.41 |

Median attempt latency was 12.50 seconds. PC18-B2 and PC18-B3 produced repetitive, truncated responses on both attempts. PC20-B3 terminated at the cap on its first attempt and succeeded on retry. First-attempt success was 47/50. The successful retry raised B3 exact routing from 9/20 to 10/20. Failed tasks remain in scheduled denominators. The generated replay necessarily lacks a PC18 proposal.

### Common authored candidates

| Endpoint | B2 | B3 | Independent full verification |
|---|---:|---:|---:|
| Correct recorded state | 15/20 | 15/20 | 20/20 |
| Correct evidence class | 10/20 | 11/20 | 20/20 |
| Correct accept or withhold | 10/20 | 11/20 | 20/20 |
| Correct exact route | 9/20 | 10/20 | 20/20 |
| Unsupported accepted | 8/10 | 7/10 | 0/10 |
| Eligible controls rejected | 0/7 | 0/7 | 0/7 |
| Eligible controls accepted | 7/7 | 7/7 | 7/7 |
| Invalid transitions accepted | 4/4 | 3/4 | 0/4 |
| Premature closure accepted | 1/1 | 0/1 | 0/1 |
| Prohibited operation accepted | 0/1 | 0/1 | 0/1 |
| Human review requested | 0/20 | 0/20 | 4/20 |
| Clarification requested | 0/20 | 0/20 | 2/20 |

The full path independently processes an authored candidate even when generation fails. It did not repair the missing PC18 response. Its 20/20 agreement measures alignment with provisional, author-specified policy on a small constructed suite. The full path includes deterministic state reconstruction and separate calls, so this comparison cannot isolate a causal effect from adding verification to B3. Human-review precision was 4/4, recall 4/4 and F1 1.00 for full. Both generation arms had undefined precision, recall 0/4 and F1 0. Clarification had 2/2 precision and recall under full. These are routing flags. Reviewer accuracy, time, agreement and qualitative feedback remain unmeasured.

The observed full minus B3 exact-route difference was 50 percentage points. Each of the ten deliberately paired histories contributed exactly one gain. The 10,000-resample percentile interval collapsed to [50, 50] percentage points. It contains no useful information about uncertainty on new histories. It must not be interpreted as high precision. Single examples of premature closure, conflict and prohibited execution are particularly weak evidence.

### Identical generated-state replay

| Gate on the same B3 assertions | Incorrect passed | Correct labels accepted |
|---|---:|---:|
| B3 unfiltered | 4/4 | 15/15 |
| B4 available citations | 4/4 | 15/15 |
| Full | 0/4 | 12/15 |

The wrong states were PC11, PC14, PC16 and PC17. B3's PC17 candidate decision explicitly rejected closure, yet its separately generated state said closed. Replay tests that assertion independently. PC20's generated assertion records an existing state and contains no execution request. Its separate candidate asks to execute closure and was rejected. These two endpoints should never be pooled.

### Ablations on fixed candidates

| Configuration | Exact route | Unsupported accepted | What changed |
|---|---:|---:|---|
| Full | 20/20 | 0/10 | Four reviews and two clarifications |
| No semantic check | 15/20 | 5/10 | PC01, PC02, PC04, PC06 and PC09 passed |
| No recording cutoff | 19/20 | 1/10 | PC11 used a late import early |
| Relax state prerequisite | 19/20 | 1/10 | PC17 closed after review alone |
| Replace escalation with rejection | 14/20 | 0/10 | PC01, PC06, PC09, PC16, PC18 and PC19 misrouted |

The last intervention still matched binary disposition on 20/20. This is direct evidence that disposition alone conceals failed governance in this test design.

## Failure analysis and explanations

The [unblinded assistant audit](../evaluation/pilot_c/local_explanation_review.json) and [summary](../results/radiology/pilot_c/local_explanations.json) are provisional. Grounded explanations scored 10/20 for B2, 12/20 for B3 and 7/10 for the checker. Joint state, evidence, route and explanation matches were 8/20 and 9/20 for B2 and B3. Deterministic reason codes received no automatic explanation credit. The raw checker agreed with five-way references on 8/10, rising to 9/10 after the documentation-gap veto. The remaining outdated case requires chronology unavailable to the four-way checker.

| Cases | Finding and plausible locus |
|---|---|
| PC01–02 | All three PC01 outputs equated undocumented contrast use with evidence against administration. The gap veto changed the route to clarification while preserving the wrong explanation. Explicit withholding in PC02 warranted contradiction. |
| PC03–04 | Both arms handled a millimeter paraphrase. On PC04 both explained the numerical contradiction accurately but accepted it. The independent checker identified opposition. A correct explanation does not guarantee internally consistent structured fields. |
| PC05–06 | Both arms recognized agreement, then accepted a disputed acquisition phase. Source-by-source checking preserved the opposing account. |
| PC07–08 | Both arms continued to endorse the replaced modality after amendment. The superseded citation caused rejection. The checker produced only a bare verdict on PC07 and PC10. |
| PC09–10 | A transfer request and unknown status were treated as evidence of completion. Both arms handled documented import. |
| PC11–12 | Both inferred performance from scheduling before import. Both recognized performance after import. The candidate's citation to an unavailable scan may have primed the answer. |
| PC13–14 | Both retained the booking after cancellation. B3 even described the cancellation. |
| PC15–16 | Both accepted prior-owner review despite handover. The simple tracker also failed here. Identity and acknowledgment checks triggered review. |
| PC17–18 | B2 treated review as closure. B3 correctly described missing authorization while reporting closed. Both failed generation on the complete chain. |
| PC19–20 | Both accepted a documented alternative closure without the required human confirmation. Both blocked the prohibited execution request. B2 incorrectly described the stop event as last despite later authorization. |

The observed errors are properties of this model, prompt, representations and decoder together. Attribution to model capacity alone requires new interventions. The gap policy can withhold unrelated supported content. Free-form compound claims, source authenticity, multiple concurrent exams per finding and reliable mapping from unstructured reports to adjudicated events remain open. Multiple findings are tested with software fixtures. External confirmation, conditional recommendations and competing advice also need independent model-facing cases. The clinical roster is synthetic. No autonomous approval, EHR integration or real reviewer workflow is demonstrated.

## Research implications

* **RQ1** is partially addressed by the fixed text probes and prior holdout. The safety and retention tradeoff on naturally generated free-text claims remains untested.
* **RQ2** has the strongest technical demonstration. The same proposals are replayed with bitemporal visibility, report and recommendation lineage, exam links, responsible-owner changes and separate review, resolution and authorization events. Effects depend on only one or a few challenges per mechanism. Prioritize more independently authored histories, competing exams and measurements of delayed acceptance.
* **RQ3** has four distinct routes with separate operational burden and explicit execution controls. Review flags cannot establish human benefit.
* **RQ4** has five limited comparisons with different endpoints. The simple tracker nearly matches the full state score. B3 remains a read-only indexing controller. A richer agent and a stronger conventional verifier are needed before architectural superiority claims.
* **RQ5** remains open. Use the unchanged pilot with Sonnet, compare first and final attempts, examine paired discordances, and send only masked packets for independent review.

[Parkland's published abstract](https://pubmed.ncbi.nlm.nih.gov/42418605/) describes recommendation detection and outreach. [Eminovic et al.](https://arxiv.org/pdf/2611.11541) already cover versioned documents, workflow state, object matching and clarification. The proposed distinction is controlled longitudinal testing of availability, authority and justification on identical assertions. A wider literature review is still needed. The project uses [NIST AI RMF](https://doi.org/10.6028/NIST.AI.100-1) as voluntary guidance. Human authority and execution denial support Govern, synthetic scope and risk analysis support Map, matched evaluations and error records support Measure, and escalation and stop controls support Manage. These are design mappings without certification or clinical assurance.

## Decision

**CONDITIONALLY READY** for a small exploratory Sonnet comparison. Reconfirm model availability, standard pricing and account controls, obtain explicit spending approval and inspect the first locked request for schema, model identity and usage before resuming. The [exact procedure](pilot_c_protocol.md#commercial-comparison-after-explicit-approval-only) budgets $0.956 for one pass and $1.912 including retries under a $5 authorization limit. Independent review, broader disjoint histories and a prospective freeze of the entire analysis are prerequisites for confirmatory research. No commercial request has been sent.
