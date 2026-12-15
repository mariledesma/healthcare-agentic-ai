# Evidence verification study

## Claim and scope

Hypothesis: evidence verification reduces unsupported recommendations while preserving useful recommendations and manageable oversight. The new runner implements the comparison; it does not establish the hypothesis. Retrieval and Q-learning are exploratory results and do not enter this primary evaluation.

The current verifier checks exact task-field consistency against the deterministic detector. It explicitly does not verify rationale truth. Therefore label the entire recommendation, including its rationale. An unsupported clause makes a mixed recommendation unsupported even when another clause is useful. Annotate the valid required tasks it actually fulfills separately. Do not infer support from a verifier decision or merely from a matching task ID.

## Five arms

| Arm | Treatment of saved proposals |
|---|---|
| rule_checklist | Deterministic tasks rendered as proposals; independently labeled |
| llm_structured | All structured proposals retained |
| llm_schema | Normalized output contract checked; no evidence lookup |
| llm_verified | Existing evidence verifier filters proposals |
| full_review | Existing WorkflowAgent verification and routing; pending review excluded from automatic release |

The last four arms consume exactly the same proposal list, with a recorded hash. The schema arm checks the normalized RecommendationAgent contract, not raw JSON decoding. Save malformed proposal elements (including null) instead of silently dropping them. A wholly unparseable generation should be stored as `[null]` and labeled as a generation failure, with the original response retained separately. Empty lists remain empty and score as incomplete when tasks are required.

Use one model/version, prompt hash, and generation configuration across the dataset. Store repeated runs under the same case ID; keep seed/model digest and raw response metadata alongside each run. The `generation` object is the common configuration and must match across runs; varying replicate seeds belong in separate run metadata. Do not treat mutations as natural generations. The runner reports origin-specific paired comparisons as well as the pooled development diagnostic.

## Dataset contract

See `data/verification/development_example.json` for a runnable, explicitly nonclinical, nonindependent fixture. Top-level keys:

- `schema_version`: `verification-study-v1`.
- `development`: all previously used `case_ids` and underlying `template_ids`, including prior experiments outside this file.
- `cases`: case ID, original `record`, all underlying `template_ids`, split (`development` or `test`), independently authored `required_task_ids`, positional `rule_labels`, and saved `runs`.
- Each run: unique `run_id`, `origin` (`natural`, `mutation`, or `fixture`), common `generation` configuration (`model`, `settings`, `prompt_sha256`), proposals, positional labels, measured `runtime_seconds` and `cost_usd` or null. Do not invent a cost for local inference; null means unmeasured.
- Each label: `support` (`supported`/`unsupported`), `error_types`, `fulfilled_task_ids`, `annotator`, and `explanation`. Resolve uncertainty through adjudication before scoring. Fulfilled tasks represent genuinely valid clauses, even for mixed recommendations, not simply claimed task IDs.

All proposals, including rule outputs, need labels. The evaluator never generates ground-truth labels from its own acceptance decision. Author required task labels by reading the record independently of detector output. The demo and unit tests use authored fixtures only and cannot satisfy this independence requirement.

## Freeze and independent review

1. Finish verifier development. Reserve genuinely new case templates and attack families with another evaluator. The included cases and all existing synthetic generator templates are development material. New random combinations of the same templates are not a holdout.
2. Save the test inputs and generated outputs, then freeze the implementation and input artifact before annotation/evaluation. A stronger prospective design commits the implementation before the separate evaluator supplies held-out inputs; retain that earlier commit as well. `freeze` records all local Python dependencies in research, agents, and policy. Commit and externally timestamp the manifest. Hashes alone cannot prove that a test was unseen or independently designed.
3. Produce the shuffled review packet. Give reviewers only that packet; keep the `.key.json` mapping private. It omits arm, origin, verifier decisions and previous labels. Proposal phrasing may still reveal source, so blinding is partial. Required-task annotation should be done separately from case records before reviewing recommendations.
4. Have two people independently label a prespecified sample across natural errors, mutation families, and valid outputs. Use identical sampled item IDs in both review packets. Report exact agreement, Cohen's kappa (null when undefined), disagreements, sample selection, reviewer qualifications and adjudication procedure. The agreement command does not establish reviewer independence.
5. Transfer adjudicated labels into the matching dataset positions using the private key. Freeze validation allows label and required-task annotations to change, but rejects changed inputs or implementation. Do not edit the verifier in response to final test findings; develop a new version and use a new holdout.

```bash
python3 -m research.verification_study evaluate --data data/verification/development_example.json --output results/verification/example.json
python3 -m research.verification_study freeze --data study.json --output frozen-study.json
python3 -m research.verification_study packet --data study.json --output reviewer-packet.json
python3 -m research.verification_study agreement --data reviewer-a.json --second-review reviewer-b.json --output agreement.json
python3 -m research.verification_study evaluate --data study.json --split test --freeze frozen-study.json --output results/verification/final.json
python3 -m unittest tests.test_verification_study
```

Outputs are exclusive-create: use a new output path for each run. No model service, database, external message, or clinical action is invoked by this runner.

## Outcomes and uncertainty

Primary outcome: unsupported recommendations automatically allowed / all unsupported recommendations. Also report supported recommendations rejected / all supported; required tasks retained / independently required tasks; review recommendations / proposed recommendations; and supported recommendations withheld (rejected or awaiting review). Zero denominators are null, not perfect scores. Report the numerator and denominator from the case/run rows.

The full system's final plan is the automatically released plan **before human decisions**. Rejected proposals remain in its review packet and contribute to review workload. Missing-task review items and review-case indicators are recorded separately because an empty plan can still create work. Actual review minutes, correction quality, reviewer availability, delays and capacity are unmeasured; recommendation counts are only a workload proxy.

Paired effects are treatment minus structured output. Repeated runs are averaged within each case; cases are then resampled together across conditions for 2,000 seeded bootstrap draws. One-case fixtures have no interval. Summary means give each case equal weight; raw rows preserve counts and repeated-run variation. Error-type totals may overlap for multi-error recommendations. Report natural and mutation strata separately; prespecify a primary natural-error analysis before final testing. No multiple-testing or clinical-population inference is implied.

Generation runtime/cost are reused across LLM arms. Measured control runtime is separate and includes verification/routing work. Rule runtime covers detection plus proposal construction and is stored in the shared runtime column. The controls make no additional model calls. CPU cost and actual review time are not priced by the runner.

## Harder evaluation and reporting

Include supported paraphrases, genuinely supported negatives, absent evidence, conflicting source observations, misleading rationales/citations, and mixed supported/unsupported clauses. Have a separate evaluator author attack families after the verifier is frozen. Include untouched natural LLM outputs and multiple generations. The existing known mutations and the included development fixture do not constitute unseen attacks.

`failure_examples` contains every unsupported allowed proposal and supported rejected proposal with its independent explanation. Inspect these alongside the source records. A false rationale with correct task fields can pass this verifier; that is a limitation to measure, not a result to suppress. Do not strengthen the abstract until real model outputs, independent labels and a held-out analysis are complete.
