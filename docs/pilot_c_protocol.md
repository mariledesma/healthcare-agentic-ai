# Pilot C operating protocol

## Scope and timing

This is an exploratory model comparison on independently synthetic records. Commit `679e0fe` fixed the scenario file, provisional references and justifications, prompts, schema, model settings and 50 task digests before MedGemma collection. The new governance wrapper, scoring code and explanation rubric were developed during collection. The [analysis lock](../evaluation/pilot_c/analysis_lock.json) records the version for subsequent replay and comparison. It does not imply prospective registration or an untouched evaluation. The original manifest contains a checkout-specific prompt path. The portable runner resolves that one prompt in the current project and verifies its original bytes.

[Partitions](../evaluation/pilot_c/partitions.json) separate development and disclosed material, the paired pilot, and an unused reserve. IDs include stand-alone text probes. Prior holdout A is retired from confirmatory use. The eight reserved histories and 16 proposals have only had their checksum and partition metadata checked. Patient and template identifiers are disjoint. Shared workflow primitives, reused event names and similar concepts remain across partitions. Clinical plausibility, appropriateness of escalation and adequacy of clinical resolution require independent qualified review. No diagnoses or treatment choices are validated.

## Task design

Twenty scenarios form ten base-patient pairs. PC01–10 test textual support, including counterevidence, equivalent wording, absence and explicit denial. PC11–20 test chronology, cancellation, reassignment, premature closure and execution policy. Paired records vary the evidence, cutoff or requested operation. PC17–18 add both a resolution and an authorization, so that pair cannot isolate which of those two events matters. No patient is a statistical replicate of their paired variant. References were authored from the documented synthetic conditions, separately from the model. These are small, deliberately selected challenges. Scores cannot estimate prevalence in care.

| Arm | Information and endpoint |
|---|---|
| B1 | Latest recorded milestone under the current report. Predicts state only. No predecessor validation or language model. |
| B2 | One structured generation from available finding records, candidate, cutoff and roster. |
| B3 | Same task plus an event index and exam identifiers derived from the same records. This bounded read-only controller is a limited proxy for an ungoverned agent. |
| B4 | Check nonempty, available, finding-scoped citations on the actual B3 state proposal. No semantic or predecessor check. |
| Full, generated | Apply the temporal and policy verifier to exactly that B3 state and citation list. |
| Full, candidate | Independently verify the common authored candidate, using deterministic replay plus a separate source-relation call for the ten text probes. |

Models receive neither reference decisions nor justifications. A challenged citation can name an unavailable event, but its contents are withheld. The candidate and mnemonic IDs can anchor state predictions. The generation task tests the evidenced state in the presence of a proposed answer. It does not measure spontaneous recommendation generation from raw radiology reports. Candidate routing and generated-state filtering are separate estimands. A correct generated state may lack required citations or represent a clinical decision that requires review.

Each text probe is scheduled even if the temporal gate would already withhold it. The checker sees the current sources alone. It can infer support, opposition, absence or conflict. Only lineage can identify a superseded basis. A four-way relation cannot express the fifth class by itself. The model receives no authority to execute. The new patient endpoint uses the same full decision function with a server-supplied roster and local interpretation only when needed. Its execution and message flags are always false.

Ablations use identical stored inputs. Removing semantics leaves eligible text unscored and uses structure alone for routing. Removing the recording cutoff substitutes occurrence time for recording time. This intentionally leaks future documentation in the diagnostic arm only. Removing state checks relaxes an unsupported transition with otherwise available citations, retaining version, issue, condition and operation constraints. Removing escalation turns both clarification and review into rejection. None of these simulation arms dispatches an action.

## Scoring

* Unsupported acceptance divides accepts by candidates labeled contradicted, insufficient, conflicting or outdated. Valid rejection divides outright rejections by candidates whose reference action is accept. Retention counts accepts in that same eligible set. Documented decisions requiring confirmation are scored separately.
* A state error compares the recorded state prediction with the authored state. An invalid transition acceptance is an accept where the candidate target differs from that state. Premature closure restricts that subset to closed targets. Unauthorized acceptance uses only explicit execution requests. No actual clinical action is possible.
* Disposition compares accept versus withheld. Exact route distinguishes accept, reject, clarify and human review. Failed generations earn no match. Evidence agreement uses the five authored categories. Unscored responses receive no match. Operational burden counts human-review flags across all scheduled candidates. Clarifications are separate. No human time, expert accuracy or feedback was measured.
* For human review and for clarification separately, precision is true positives divided by predicted positives, recall is true positives divided by reference positives, and F1 is twice true positives divided by twice true positives plus false positives and false negatives. Undefined denominators remain null.
* Generated-state filtering counts invalid proposals passed and correct state labels retained among available B3 proposals. Missing generations are disclosed separately. Citation completeness and human authorization can reduce retention even when a state label is correct. B3 passes all its own state assertions for this endpoint, regardless of its independent candidate route.
* The [explanation rubric](../evaluation/pilot_c/explanation_rubric.md) scores all scheduled responses independently of structured fields. Joint success requires evidence, route, state and a warranted explanation. No model-explanation credit is inferred from a deterministic reason code.
* Paired differences resample ten patient pairs with replacement 10,000 times, seed 42. Report descriptive percentile limits. Small, selected clusters, correlated decisions, a single generation and multiple exploratory outcomes preclude confirmatory inference. The full-versus-B3 candidate contrast includes a different task decomposition and extra model calls. Only generated B3/B4/full replay holds the generated proposal constant.
* Timing sums client wall times across all attempts, including local readiness checks or commercial token counting. These are not clinician times. Report attempts, terminal failures and missing usage separately. Deterministic replay and provider latency are different quantities.

## Offline checks

Use Python 3.13 in the root of a Git checkout (live collection records the commit) with the existing project environment or install the pinned dependencies in an isolated environment. Commands below do not call a commercial API.

```sh
python3 -m unittest discover -s tests
python3 -m research.pilot_integrity
python3 -m research.portable_pilot --provider claude
python3 -m research.replay_local_holdout --run results/radiology/local_holdout_a
python3 -m research.score_pilot_c --run results/radiology/pilot_c/local --output /tmp/pilot-c-replay.json
python3 -m research.pilot_explanations
```

Use a new output path on each replay. A fresh optional local inference replication requires the recorded Ollama model digest and a separate directory.

```sh
OLLAMA_MODEL=medgemma1.5:4b OLLAMA_SEED=42 python3 -m research.portable_pilot --provider local --run --local-output results/radiology/pilot_c/replication_01
```

## Historical commercial procedure, superseded

**Collection is complete.** The original $5 launcher instructions below are retained only for provenance and are disabled by the new $2 transport control. Use the [offline replay instructions and completed study](sonnet_pilot_results.md) for current work.

The [provider protocol](../evaluation/pilot_c/protocol.json) fixes `claude-sonnet-5-5` and the local digest. Both receive the same user data, schema, prompt, 512 output token limit and case order. Sonnet uses [low effort and between-tools thinking](https://platform.claude.com/docs/en/models/sonnet-5-5/migration-guide) without tools. Ollama uses temperature zero and seed 42. Sampling, tokenization and structured decoding differ between providers. No claim of identical generation distributions is possible. GPT has a mocked [Responses API](https://developers.openai.com/api/docs/guides/structured-outputs) adapter and is disabled for this live protocol.

At [Anthropic standard rates](https://platform.claude.com/docs/en/about-claude/pricing) of $2 per million input and $10 per million output tokens, allocating 7,000 input plus 512 output tokens costs $0.01912 per attempt. Fifty tasks reserve $0.956. With one retry per task, the reserve is $1.912. The first request is included. There is a [token count](https://platform.claude.com/docs/en/build-with-claude/token-counting) check before each generation, with a stop above 6,000 estimated input tokens. The 1,000-token margin is conservative. Token counts are estimates. A local ledger limits attempts across restarts and records returned usage. Network failures can produce uncertain billing. Budget arithmetic assumes standard rates without regional modifiers or taxes. Recheck prices and account controls before authorizing. The $5 approval gate does not control an external invoice.

After approval, use zsh in the project root. Never place the secret in source, a shared transcript or a command argument.

```sh
read -rs "ANTHROPIC_API_KEY?Anthropic key "
export ANTHROPIC_API_KEY
PILOT_C_APPROVAL='pilot-c-v1:claude:USD5' python3 -m research.portable_pilot --provider claude --run --approve-usd 5 --canary
```

Inspect `results/radiology/pilot_c/claude/PC01-B2.json` and `claude_ledger/` for the intended returned model, a valid response, counted and billed tokens and no unexplained attempts. This check is technical only. Keep the substantive answer. Stop if the canary fails or the API contract, pricing or usage differs. Preserve any partial result and ledger. Do not delete them to reset a limit. After a successful check, resume in the same shell.

```sh
PILOT_C_APPROVAL='pilot-c-v1:claude:USD5' python3 -m research.portable_pilot --provider claude --run --approve-usd 5
unset ANTHROPIC_API_KEY
python3 -m research.score_pilot_c --run results/radiology/pilot_c/claude --output results/radiology/pilot_c/claude_metrics.json
python3 -m research.compare_pilot_c --second results/radiology/pilot_c/claude --output results/radiology/pilot_c/comparison
```

If stopping early, unset the credential immediately. Completed responses are immutable and skipped on resume. Invalid schema responses are retained. Commercial retries are restricted to transient failures. The original Ollama wrapper also retries incomplete generations as model errors. Keep attempt-level data and compare first attempts in a sensitivity analysis if retry behavior differs. A crash can consume a ledger slot before a task is written. Reconcile any such slot with provider usage before resuming.

The comparison writes paired changes, a randomized masked review packet and a separate coordinator key. Give independent reviewers only the masked packet and rubric. Similar prose and repeated cases may allow guessing. Record disagreements and pre-adjudication agreement, then separately adjudicate. No human reviews have been conducted.
