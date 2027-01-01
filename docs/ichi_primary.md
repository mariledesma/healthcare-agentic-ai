# ICHI Systems short paper · primary protocol v2.1 · January 1, 2027 · single-author study

**Rubric locked, author labels and prospective run not frozen.** No recruitment or external rating. All references are single-author operational judgments. No clinician validation or inter-rater measures. This version supersedes the earlier 64-independent-rating plan. Changes were made before primary collection after the redundancy audit. No primary results have been collected in this phase.

**Question.** Can temporal and clinical event verification improve the reliability of agentic AI decisions in longitudinal radiology follow-up beyond citation validation and LLM verification while retaining supported decisions?

**Scope.** Target PERFORMED only. Keep the [nine-event framework](ichi_short.md) as context. [Eminovic et al.](https://arxiv.org/abs/2611.11541) already evaluate pre-action safeguards. Measure failures despite real citations, the cost in lost valid releases and disagreement between decisions and observable justifications. No priority or clinical effectiveness claim. Recovery, reconstruction, source-order reversal, MedGemma and PhysioNet remain separate from this primary analysis.

## Independence and units

At commit 5b44127, [the audit](../evaluation/primary_v1/audit.json) compared cutoff-eligible and complete source sets against 2,053 JSON/JSONL files from 13 named synthetic archives. It found 129 distinct recognizable record sets and zero matching complete charts or candidate IDs/primary keys. Eight of 24 document strings occurred previously. Match ignores source order, arbitrary IDs, patient code and section, keeping text, times, actor, version, examination, cycle and links. Only recognized sources/records arrays were normalized. Git review shows design.json introduced in 6e9dd32 and unchanged through that snapshot. The developer knew the generator and shared rule concepts. Private, deleted, unrecognized, partial or paraphrased exposures cannot be excluded. Confirm with the investigator before freeze. This is an internally authored challenge with author-established labels planned, not an independent external cohort.

There are 32 distinct paired interventions from eight families, 64 original rows plus 64 order controls. After removing synthetic IDs there are 12 distinct starting charts. Four starting charts occur six times each. Each is counted once, leaving 44 distinct cutoff views, unchanged by deduplicating before versus after eligibility filtering. Each view gets one author reference, one agent episode and one matched set of verifier outcomes. Never use the original family or patient number as input. Reuse outcomes through the private mapping for secondary paired contrasts only. The source review shows exactly what was available at cutoff, so a later record is indistinguishable from a missing one. Do not claim this design directly measures resistance to exposure to future records.

## Comparisons and authority

Use Claude Sonnet 5.5 (claude-sonnet-5-5), low effort, between_tools, 512 output tokens per call and one generation per distinct request. No clinical writes. Eligibility requires matching patient, unique evidence IDs and occurrence no later than recording no later than cutoff. Replace synthetic patient codes with opaque unit IDs before model input. Expose only a directory of opaque IDs, exam, cycle and recording times plus task and roster. Use a read-only lookup by source ID. Allow every source once, one or more per call, up to four read calls without replacement. Permit a finish decision after the first read, then one proposal. Log returned records, actions, stop reason, tokens and costs. A fixed prompt chain alone cannot establish agency. Report observed variation and first-pass coverage. Lock directory implementation, prompts and actual model availability after a separate development-only smoke test.

Independent tracker and raw agent are standalone baselines. Pass identical raw acceptances and the entire eligible chart to research.typed.primary. Citation veto requires nonempty authentic IDs. Plain and rubric reviewers may inspect the chart and must return accept plus supported to release. The deterministic veto requires original sufficient citations and event proof. Release also requires that the agent saw its citations. Other vetoes evaluate the entire eligible chart. Report visibility separately. Record difference in citation requirements. None may promote withholding. Vetoes are binary and do not create a new disposition. Simulated approvals never execute clinical actions. No model-based self-grading.

## Estimands and analysis

Use a fixed denominator of unique author-audited states by support stratum. Report unsupported releases / all nonsupported states and retained releases / all supported states jointly. Repeat among original acceptances in each stratum. The first comparison is event minus rubric, then event minus plain and citation. Negative unsupported-release differences and positive retention differences favor the event gate. No composite score, superiority threshold or safety certification. Report paired discordances and percentage-point differences. A zero denominator is undefined.

Resample the 12 connected groups sharing baseline or intervention states (eight pairs and four groups of seven states), resampling whole groups with replacement 10,000 times, seed 42. Compute ratios of summed counts, percentile 95% intervals, record draws lacking denominators and flag degenerate intervals. These are descriptive sensitivity summaries only. Shared authorship and template dependence remain. Report leave-one-family-out ranges after deduplicating each retained roster. Secondary 32-pair analysis credits a change when both endpoints match author-audited release permission, with changed and unchanged reference pairs separate. Do not treat reversals or reused endpoints as new patients.

Report raw agent and tracker exact dispositions, simulated review flags, unnecessary review among non-review states, citation sufficiency, missingness, reads, latency and spend. The author codes the original proposal per chart separately before viewing arm outcomes, under the [fixed rubric](../evaluation/solo/rubric.md). Source coding precedes primary inference. Tabulate correct/valid, correct/invalid, incorrect/valid and incorrect/invalid. Exclude missing or unevaluable ratings only from joint denominators and count them separately. Report correct/invalid among evaluable correct and all evaluable proposals. Report author dependence and possible confirmation bias. No chain-of-thought claim.

## Failure handling and release gate

Preserve every attempt. No retry for incorrect, truncated or malformed responses. A failed preflight token count may be resumed. A generation transport error stops collection pending reconciliation without automatic resubmission. Never impute an acceptance. Fail closed operationally, count failures separately, include them as nonreleases in all-state denominators and repeat on common completed cases. Report worst-case unsupported acceptance if every failed opportunity were released. Do not present failed calls as verified negatives.

## Author checklist

1. Review [evidence and secondary-use boundaries](solo_sources.md). No participant-derived data, external coding or new clinical records in the primary study. Check applicable institutional policies. Previous coordination materials are archived.
2. From the project root run the commands below. The local workbook has already been generated on this Mac. Use workbook generation only in a fresh checkout. Read each record and make your own judgments without inspecting model output. Select decisive IDs. For missing evidence, include IDs establishing the obligation. Write an explicit basis, record ambiguity or “none”, resolve it, and mark each item checked. Export and resume as needed. Save the final export as solo_work/author-audit.json. No automatic assignment or agreement metric.
3. Review prior exposure and document any exceptions. Before primary inference lock the audited file, provider parameters, controller hash, scoring, provenance declaration and ceiling. Do not silently change an ambiguous rule. Version deviations before inference. Protect the locked file locally. No primary run is authorized by the status check. No credentials or external records are required for this step.

```sh
source ../healthcare-agentic-ai/.venv/bin/activate
# Fresh checkout only
python -m research.solo_reference workbook
open solo_work/author-final.html
# After copying your final download to solo_work/author-audit.json
python -m research.solo_reference check
python -m research.primary_ready
```

4. Check validates structure, identifiers and route compatibility only. Resolve all 44 personally. Review the provenance audit and past development exposure. Create private solo_work/provenance.json with JSON booleans `personally_audited` and `confirmed_no_primary_tuning` and nonempty string `prior_exposure` explaining what you saw and when. Only affirm what you can substantiate. If unsure, stop before locking and record a deviation. No workbook, answers, declarations or lock files go to GitHub.
5. After personal signoff and agreement on the cost cap, run the following once. They do not start inference.

```sh
python -m research.solo_run | diff - evaluation/solo/primary_candidate.json
python -m research.solo_reference lock-author-audit
python -m research.solo_run lock
python -m research.primary_ready
```

6. Require LOCK VERIFIED, explicit start instruction and a current account check before collection. Only the operator then runs `python -m research.solo_run collect-approved` once, serially, without competing jobs. No primary data in the development Batch. Calls bind to source mapping, request hash and archived receipt. Include failed generations. Preserve incomplete traces and report partial counts separately. Inspect no arm scores before coding. After collection `python -m research.solo_run replay` checks saved responses offline. Use `python -m research.solo_results prepare` once. In private solo_work/justifications.json leave case and proposal unchanged. For each generated proposal enter validity (valid, invalid, missing, unevaluable), citations (sufficient, insufficient, unevaluable), decisive (array of relevant document IDs) and basis per rubric. Run `python -m research.solo_results score` only afterwards. This is single-author assessment, with possible recall bias.

## Candidate changes before collection

Source ID strings that may suggest document roles are replaced by opaque IDs consistently for listings, observations, links, tracker and vetoes. The private workbook retains source IDs. Structured metadata can still reveal relevance. The agent can choose every record at once. Report counts of multi-read episodes, early stops, exhaustion and first-pass records. Inspect whether later choices actually address earlier stated gaps before claiming adaptation. Eligibility filtering is shared, so primary contrasts cannot establish incremental benefit of excluding future records. The primary prompts share the existing policy, including a general rejection instruction for outdated evidence. The author rubric specifies clarification when no advice is active. Report this mismatch separately in exact-route errors. Both withhold.

Using [standard Sonnet rates](https://platform.claude.com/docs/en/about-claude/pricing), 44 × (4 read decisions + 1 proposal + at most 2 vetoes) gives up to 308 slots. At 2,000 input and 120 output tokens each this would be $1.6016. These token lengths are assumptions. The conservative reservation of 7,000 input and 512 output per slot gives $5.88896 unconstrained. The candidate stops at $1.90 or earlier to protect $1. Count prompts before each request, stop above 6,000 counted inputs. No cache writes or paid retries. Estimated available above reserve after development $1.971569. A stop requires reporting incomplete coverage and a documented funding decision before further work. No performance-dependent extension.

**Timing.** Jan 1–9 personal audit and version lock, Jan 10–16 primary experiment and explanation audit, Jan 17–22 writing and reproducibility. Submit only completed results. External validation and extra recovery experiments can be deferred.
