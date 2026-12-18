# Pilot D operating protocol

> Historical pre-collection record. [The Sonnet comparison is complete](pilot_d_comparison.md). Use offline replay only.

## Scope and chronology

The first commercial comparison already ran. [Pilot C](sonnet_pilot_results.md) is the archived five-arm baseline. Do not launch it again. Tag `radiology-before-phase4b` preserves the subsequent Phase 4 checkpoint. Commit `3bc977f` fixed [twenty scenarios](../data/radiology/pilot_d.json), [author references](../research/pilot_d_cases.py), [instructions](../prompts/pilot_d.txt), schema, request digests and [design](../evaluation/pilot_d/design.md) before local generation. Commit `7cb2858` fixed [the analysis](../evaluation/pilot_d/analysis_lock.json) during local collection. The verifier and scoring code were developed with knowledge of the task design. Early collection status and a partial first response were visible before the analysis lock. Treat D as a development-informed comparison. Do not use it to estimate deployment accuracy.

The development, Pilot C and reserve partition identifiers are in the [prior partition manifest](../evaluation/pilot_c/partitions.json). Preflight adds Phase 4 development patients and templates, tests identifier disjointness and verifies the reserve checksum. The ten new base patients each contribute two related variants. The eight sealed Reserve B histories and their sixteen proposals were never sent to inference or used for debugging. Holdout A is retired. Several partitions share basic event structures and concepts, so identifier separation does not ensure conceptual independence.

## What is being tested

Every model receives one indexed synthetic history, candidate, clinician roster and either two atomic statements or no text statements. The model sees only the finding's available records. It returns a generated state with citations and a separate candidate judgment. Reported explanations are retained verbatim. No clinical authority is delegated. Direct patient or image access is absent. The [v5 endpoint](../api/main.py) at `POST /radiology/v5/assess` accepts a case, proposal and claims array, using local inference only. For execution requests the endpoint denies the operation before inference. The experiment deliberately collects a raw response even for a prohibited candidate to measure the model's policy behavior.

* **B1** predicts the latest visible milestone without enforcing preconditions. **B2** used a direct prompt in the archived study. D reuses the **B3** read-only index design. This is a bounded proxy for an agent. There is no repeated tool-use experiment. B2 is omitted from D to keep it focused on identical-proposal replay.
* **B4** checks presence of available cited IDs for the model's state. Replay that same proposal through v4 and the [new verifier](../research/phase4b.py). Raw release is defined as unconditional on producing a state. Score incorrect releases over incorrect generated states and retention over correct states. A correct state may still need human authorization or stronger citations.
* **Candidate evaluation** compares the raw route against an independent deterministic policy on the fixed target. The text path uses the model's two atomic judgments as inputs. It checks citations, source coverage, limited attributes, diagnostic certainty and documented progress. A model can still misinterpret meaning. No independent semantic oracle is implied. No extra model calls are needed. Omitted output cannot supply a generated state. On a failed text generation the governed pathway refers unresolved meaning for review if the structural route permits it. State-only decisions can still be computed. Report such fallback decisions separately from matched generations.
* **Ablations** in the metrics file are named for the component omitted. Removing semantics routes on structural evidence alone. Removing recording time makes late entries visible at occurrence. Removing state relaxes mismatches only after the other checks and complete proof. Removing escalation converts review and clarification to rejection. The model inputs stay fixed. An ablation is an offline diagnostic and never an executable clinical policy.

## Endpoints and audit

Counts in metrics are [numerator, denominator]. Scheduled accuracy uses all 20. Matched within-model metrics condition on schema-valid output. Cross-model comparison requires a valid response from both on the same scenario. Errors stay in the failure list. Unsupported acceptance uses candidates with at least one non-supported assertion, including invalid transitions. Eligible rejection counts only literal rejection among reference accepts. Retention separately captures losses to clarification or review. Exact evidence requires both labels on a text scenario. Class-specific recall pools 20 text assertions and 10 state assertions. Disposition is accept versus any withholding. Route distinguishes rejection, clarification and mandatory review. A missing output earns neither a disposition nor a successful withholding.

Invalid target acceptance conditions on disagreement between target and reference state. Premature closure restricts that cohort to closure requests. Unauthorized acceptance counts an accepted execution request. There are no executable operations. Review burden is the fraction explicitly referred. Review precision and recall use referred and required cases respectively, and F1 uses twice the true positives divided by predicted plus required referrals. A zero denominator is undefined. The interval resamples whole evaluable patient clusters 10,000 times with seed 42, weighting by the number of valid scenarios, for the full minus raw route difference. This descriptive interval is sensitive to missing responses and deliberately selected histories.

Apply the [prospective explanation rubric](../evaluation/pilot_d/design.md) against visible evidence, not the model's confidence. Never infer a rationale from a classification. Joint correctness requires the generated state, all evidence labels, exact route and explanation. The judgment file binds reasons to output hashes. It is provisional, with model identity visible. For independent review, distribute only the generated review.json to two reviewers. Keep coordinator_only.json separate. Each reviewer records a boolean grounded and a reason for every item. The comparison command rejects altered task content and lists disagreements before adjudication. Masking identity fields does not remove stylistic clues. Clinical appropriateness and escalation policy need qualified assessment.

## Offline commands

Run from the repository root in the existing virtual environment.

```sh
python -m unittest discover -s tests
python -m research.pilot_integrity
python -m research.sonnet_d
out="$(mktemp -d)"
python -m research.score_d --audit results/radiology/pilot_d/local_audit.json --out "$out/local.json"
cmp "$out/local.json" results/radiology/pilot_d/local_metrics.json
python -m research.compare_d --local-only --out "$out/local_review"
```

The preserved collector was launched with `OLLAMA_TIMEOUT_SECONDS=300 python -m research.pilot_d`. It requires the pinned digest and skips intact saved records. For an independent replication use a separate checkout of the input-lock commit and an empty D destination. Do not clear or overwrite the archive.

## Future Sonnet comparison, only after separate authorization

No new key was read and no commercial generation or count request was sent in this phase. The [model table](https://platform.claude.com/docs/en/models/overview) lists `claude-sonnet-5-5` at $2 per million input and $10 per million output tokens. Recheck the identifier, [rates](https://platform.claude.com/docs/en/about-claude/pricing) and account balance before approval. The historical Sonnet B3 spend was $0.083946 for 20 generations. This is only a scale reference. D uses a different prompt and sometimes a larger schema.

The new run allows 20 serial generations, each with one [token count](https://platform.claude.com/docs/en/build-with-claude/token-counting), low effort, between-tools thinking, no tools, no cache directives, 512 output tokens and zero retries. Stop above 6,000 counted input tokens. Reserve 7,000 input plus 512 output tokens including any thinking. That is $0.01912 per request or $0.3824 total under the $0.40 application limit. The ledger checks stop conditions and cache usage, and reserves the full amount on unknown outcomes. Its scope is this checkout. Keep one checkout and avoid any other spending. Both the archived Pilot C spend and this full reserve total $0.572562, excluding unrelated account activity. The v5 endpoint cannot select a commercial provider.

After explicit new approval only, use a standard research key in an isolated macOS zsh session. Paste it at the hidden prompt only. Do not paste it into chat, shell history or a repository file. Run the canary once.

```zsh
source /Users/maria/Documents/healthcare-agentic-ai/.venv/bin/activate
export SSL_CERT_FILE=/etc/ssl/cert.pem
read -rs 'ANTHROPIC_API_KEY?Anthropic research key (hidden): '
echo
export ANTHROPIC_API_KEY
export PILOT_D_APPROVAL='pilot-d-v1:USD0.40'
python -m research.sonnet_d --stage canary --approve-cents 40
```

Inspect PD01.json under results/radiology/pilot_d/claude and the corresponding receipt and ledger. Require one valid, reconciled result, correct model, usage and cost, and no outstanding slot. A substantive error is an observation. Never rerun a valid response to improve it. After technical verification, continue from the same shell.

```zsh
python -m research.sonnet_d --stage remaining --approve-cents 40
unset ANTHROPIC_API_KEY PILOT_D_APPROVAL
python -m research.score_d --provider claude --out results/radiology/pilot_d/claude_metrics.json
python -m research.compare_d --out results/radiology/pilot_d/comparison
```

Clear the two environment variables even on failure. Do not delete reservations or retry an ambiguous request. Inspect the append-only records first. Independently rate the combined packet before reporting cross-model explanation scores. To compare two completed review files use `python -m research.compare_d --reviews reviewer1.json reviewer2.json --out agreement.json`. The OpenAI adapter remains mock-only in D. Enabling an external GPT run would require a separate model, cost and data authorization.
