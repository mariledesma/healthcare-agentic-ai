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

python3 -m uvicorn api.main:app --reload
```

Output paths must be new. The CLI without `--semantic` or `--generate` remains a clearly labeled structured-only comparison. Files without claims/rationale return semantic `not_applicable`; they do not demonstrate semantic verification. Environment variables are read from the process; the client does not implicitly load `.env`.

`GET /radiology/model` reports local model availability and digest. `POST /radiology/generate` takes `{"case": ...}`. `POST /radiology/verify` takes `{"case": ..., "proposal": ..., "semantic": true}`; semantic verification defaults to true on the API. These are local synchronous development endpoints, without authentication, queues or production concurrency controls.

## Proposal and decision contract

A generated proposal has finding_id, target_state, evidence_ids, rationale, and claims. Each claim has text and evidence_ids. Semantic input includes only current-report, matching-finding events available by the evaluation cutoff. Generation receives no reference labels or expected decisions. The checker receives the original claim text and current evidence, not the generator's internal deliberation.

The checker returns supported, contradicted or insufficient for every supplied claim ID, including the full rationale. A contradiction rejects; insufficient support escalates; all-supported judgments can retain structural acceptance. Missing citations, unknown text fields, fabricated evidence spans, incomplete claim coverage, bad JSON, truncation and model errors escalate. Source quotes must match literal fields in current records. Valid paraphrases need not exactly match the source, but their supporting quoted spans must exist. The generator and checker currently use the same model in separate calls; correlated errors remain possible.

The checker validates evidence spans and coverage in code. The entailment classification itself is model-assisted, not a proof of truth. An exact quote may still be interpreted incorrectly. Test mixed claims, numbers, negations, benign quotes, injected instructions and amended reports against independent labels before making reliability claims. The current 4-probe suite is authored development material, not a held-out semantic benchmark.

A semantic model verdict cannot authorize an action, determine a clinical follow-up interval or close a case. Accepted results remain research assertions. Human-review identities and clinical decisions are still unauthenticated prototype data.

## Reproducibility

Run artifacts retain source snapshots, raw proposal, parsed judgments, raw assistant response, input/prompt/schema hashes, model tag/digest, seed, settings, per-call token counts and runtime. Separate generation and verification calls remain identifiable. Timing includes readiness checks. Local runtime cost is unmeasured (`cost_usd: null`); no zero-cost compute claim is made. The model tag can change, so compare recorded digests. Fixed seed/settings do not guarantee identical hardware/runtime behavior.

No model thinking trace is requested or stored. Evidence explanations describe source support. Failed runs preserve returned response text where available. Audit logs contain synthetic source text and should still be handled as research artifacts.

Ollama integration uses its documented [chat API](https://docs.ollama.com/api/chat) and [schema-constrained output](https://docs.ollama.com/capabilities/structured-outputs). Local validation remains necessary even when a schema is supplied.

## Initial live observations

The first four MedGemma probes (`results/radiology/semantic_smoke_01`) all escalated because returned quotations or evidence spans did not pass local validation. The subsequent generated proposal incorrectly selected scheduled even though reviewed evidence was present; temporal governance rejected it. This is a natural model failure retained for inspection.

After adding an explicit catalog of source fields/quotes, `semantic_supported_v2.json` accepted the supported statement with valid spans. The debugging session involved prompt revisions; per-call prompt/input hashes are recorded. Do not aggregate these runs as a fixed-protocol benchmark or claim accuracy improvement from one repeated case.

The revised negative-control run (`semantic_unsupported_v2.json`) falsely accepted a confirmed-malignancy claim despite the report stating that no malignancy diagnosis was established. Its citations passed deterministic validation. This is a substantive model entailment failure, not a parser failure, and demonstrates that valid source quotes do not establish correct interpretation. The prototype's accept output is a research classification only; these observations do not justify autonomous semantic approval. Both the positive and negative reruns are retained for further independent labeling and analysis.
