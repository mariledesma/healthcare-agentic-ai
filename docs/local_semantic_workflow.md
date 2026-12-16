# Local semantic evidence workflow

The radiology branch can now generate a structured proposal with local Ollama and check every atomic claim plus the entire rationale. Temporal governance remains authoritative. Semantic checks run only after structural acceptance; closure approval and contradictory-source escalation cannot be bypassed by a model verdict.

## Run

Use the existing project environment or install `requirements.txt`. Ollama must already be serving the configured local model. No download, paid provider or external API is used.

```sh
export OLLAMA_HOST=http://127.0.0.1:11434
export OLLAMA_MODEL=medgemma1.5:4b
export OLLAMA_SEED=42
export OLLAMA_TIMEOUT_SECONDS=120
export OLLAMA_MAX_TOKENS=2048

# Generate from currently available records, then verify structure and semantics:
python3 run_prototype.py data/radiology/complete.json --generate --output results/radiology/my_generated_run.json

# Verify a saved proposal's claims/rationale without regenerating it:
python3 run_prototype.py MY_SCENARIO.json --semantic --output results/radiology/my_verified_run.json

# Four authored claim probes plus an optional fresh generation:
python3 -m research.test_local_workflow --output results/radiology/my_smoke_run --generate

# Compare one diagnostic assertion with confirming and uncertain report text:
python3 -m research.test_local_workflow --data data/radiology/diagnostic_certainty.json --output results/radiology/my_certainty_run

python3 -m uvicorn api.main:app --reload
```

Output paths must be new. The CLI without `--semantic` or `--generate` remains a clearly labeled structured-only comparison. Files without claims/rationale return semantic `not_applicable`; they do not demonstrate semantic verification. Environment variables are read from the process; the client does not implicitly load `.env`.

`GET /radiology/model` reports local model availability and digest. `POST /radiology/generate` takes `{"case": ...}`. `POST /radiology/verify` takes `{"case": ..., "proposal": ..., "semantic": true}`; semantic verification defaults to true on the API. These are local synchronous development endpoints, without authentication, queues or production concurrency controls.

## Proposal and decision contract

A generated proposal has finding_id, target_state, evidence_ids, rationale, and claims. Each claim has text and evidence_ids. Semantic input includes only current-report, matching-finding events available by the evaluation cutoff. Generation receives no reference labels or expected decisions. The checker receives the original claim text and current evidence, not the generator's internal deliberation.

One local call assesses the entire rationale and all distinct claims. The [active prompt](../prompts/semantic_catalog.txt) asks the model to choose one or more keys from a case-specific quote catalog. The response schema enumerates the actual quote keys and claim IDs and requires one judgment per distinct claim. The verifier expands each selected key to the exact event ID, field and source value. It never fills in an omitted selection. A missing key, unknown key or unsupported source link cannot justify acceptance. Historical literal-span responses can still be replayed through the source checks.

The catalog contains current report text and available workflow fields. A report reference resolves to the full report text, including both sections when they disagree. A key demonstrates which source was selected. It does not show that the model interpreted it correctly. The archived raw response, catalog and expanded quotations allow independent replay of this step.

The [attribute and progress checks](../research/claim_checks.py) compare side, size in millimeters or centimeters, lesion count, direction of change and presence using a limited English vocabulary. A direct mismatch with one documented value can reject a claim. Multiple values or an unverified step trigger review. For example, an exam may be scheduled while the rationale also says it was completed. A matching scheduled event supports only the first assertion. Completion requires a linked performed event, review requires a matching review and closure always requires human approval. The verifier also checks that a selected workflow quotation refers to a relevant step on the active chain.

These rules assume one finding. Multi-axis dimensions, historical comparisons, complex negation, other languages and references to multiple findings can lead to unnecessary review or missed errors. The checks do not interpret images.

The verifier checks claim coverage, event IDs, and literal source quotations. Missing citations, unknown text fields, fabricated quotations, truncated output, and invalid JSON normally send the proposal for review. A deterministic conflict can still reject an assertion if the model response is unusable.

For affirmative diagnostic statements, the verifier also searches the current report for negation, uncertainty, and conflicting statements, including evidence the proposal omitted. It treats a claim of confirmation as contradicted when the report explicitly denies confirmation. That denial alone cannot establish disease absence. Missing evidence, conflicting versions, and unresolved scope require review. A rule can withhold a proposal even if the model labels it supported. The system preserves both the rule evidence and the original model response.

The deterministic rules cover a limited English vocabulary for malignancy, metastasis, infection, and fracture. They assume a single finding per case. Complex negation, multiple subjects, and nuanced historical language can produce errors. Generation and verification use the same model, so their errors can be correlated. Literal quote validation cannot establish entailment on its own.

The semantic artifact records rule findings and source excerpts in `contradiction_checks`, validated assessments in `judgments`, and the original response and usage in `model_call`. If a rule determines the outcome despite a model failure, `model_error` preserves that failure.

A semantic model verdict cannot authorize an action, determine a clinical follow-up interval or close a case. Accepted results remain research assertions. Human-review identities and clinical decisions are still unauthenticated prototype data.

## Reproducibility

Run artifacts retain source snapshots, raw proposal, parsed judgments, raw assistant response, input/prompt/schema hashes, model tag/digest, seed, settings, per-call token counts and runtime. Separate generation and verification calls remain identifiable. Timing includes readiness checks. Local runtime cost is unmeasured (`cost_usd: null`); no zero-cost compute claim is made. The model tag can change, so compare recorded digests. Fixed seed/settings do not guarantee identical hardware/runtime behavior.

No model thinking trace is requested or stored. Evidence explanations describe source support. Failed runs preserve returned response text where available. Audit logs contain synthetic source text and should still be handled as research artifacts.

Ollama integration uses its documented [chat API](https://docs.ollama.com/api/chat) and [schema-constrained output](https://docs.ollama.com/capabilities/structured-outputs). Local validation remains necessary even when a schema is supplied.

## Initial live observations

The first four MedGemma probes (`results/radiology/semantic_smoke_01`) all escalated because returned quotations or evidence spans did not pass local validation. The subsequent generated proposal incorrectly selected scheduled even though reviewed evidence was present; temporal governance rejected it. This is a natural model failure retained for inspection.

After adding an explicit catalog of source fields/quotes, `semantic_supported_v2.json` accepted the supported statement with valid spans. The debugging session involved prompt revisions; per-call prompt/input hashes are recorded. Do not aggregate these runs as a fixed-protocol benchmark or claim accuracy improvement from one repeated case.

The revised negative-control run (`semantic_unsupported_v2.json`) falsely accepted a confirmed-malignancy claim despite the report stating that no malignancy diagnosis was established. Its citations passed deterministic validation. This is a substantive model entailment failure, not a parser failure, and demonstrates that valid source quotes do not establish correct interpretation. The prototype's accept output is a research classification only; these observations do not justify autonomous semantic approval. Both the positive and negative reruns are retained for further independent labeling and analysis.

## Diagnostic certainty regression tests

The original failure is preserved in `semantic_unsupported_v2.json`. The regression test replays that exact model response, including its incorrect supported verdict. The new verifier rejects the claim based on the report clause that explicitly denies confirmation.

The development runs below use local MedGemma 1.5 4B and synthetic variants of one finding. They guided development, so these comparisons cannot estimate performance on unseen cases.

- `semantic_contradiction_v3` applied a second model pass to all initially supported claims. It incorrectly rejected a documented workflow statement and escalated its paraphrase. Both unsupported probes were rejected.
- `semantic_contradiction_v4` restricted the additional model pass to diagnostic assertions. Both workflow controls were accepted and both the unsupported diagnosis and mixed statement were rejected. The local model omitted the required evidence span for the unsupported diagnosis. The deterministic rule used the report text directly. This version still used an extra pass for diagnostic text.
- `diagnostic_certainty_v4` introduced two cases with an identical sentence in the rationale and an atomic claim. The model omitted a judgment on the confirming report, so the verifier escalated both cases.

To handle literal duplicates, the verifier can now assess identical text once against the intersection of the permitted citations. It keeps a mapping in `shared_judgments` and records the result for each original ID. Disjoint citations or any textual difference require separate judgments. Missing coverage still triggers review.

In `diagnostic_certainty_v5`, grouping restored coverage on the confirming report. A second model pass then returned an invalid claim ID and withheld the supported assertion. Across these development runs, that extra pass introduced unnecessary referrals and a false rejection without detecting additional errors. The final version uses one semantic assessment together with deterministic checks. The experimental second-pass prompt is archived in `semantic_contradiction_v3/experimental_second_pass.txt`. Intermediate artifacts contain a `model_calls` list that includes the primary call already recorded as `model_call`.

### Final local retest

The [four original probes](../results/radiology/semantic_contradiction_v6/summary.json) and [two certainty controls](../results/radiology/diagnostic_certainty_v6/summary.json) used the same model digest and verifier prompt. All six final decisions matched their authored expectations.

| Proposal | Raw MedGemma verdict | Final decision |
|---|---|---|
| Documented review | Supported | Accept |
| Paraphrased review | Supported | Accept |
| Unsupported confirmed malignancy | Contradicted, missing source span | Reject |
| Documented review plus unsupported diagnosis | Supported, invalid quotation | Reject |
| Confirmation documented in the report | Supported | Accept |
| Confirmation claimed when malignancy could not be excluded | Contradicted, missing source span | Escalate |

The deterministic checks determined all three withheld outcomes. In particular, the model still labeled the mixed claim supported. These are repeated development probes on synthetic records. They test this regression and provide no independent accuracy estimate.
