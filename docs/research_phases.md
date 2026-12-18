# Radiology research phases

Phase 4 is in local development. See the [Phase 4 implementation and local checks](phase4_local.md). Phase 3 pilot collection is complete. The [local pilot report](pilot_c_results.md) documents completed engineering checks, model failures and remaining conditions. See the [Sonnet comparison](sonnet_pilot_results.md) for the $0.190162 pilot estimate, timing and scope of Phase 4.

| Phase | Models | Work and decision point | Planned API spend |
|---|---|---|---:|
| 1. Local baseline | MedGemma 1.5 4B | Test verification, repair implementation errors, validate schemas and agent outputs, check policy enforcement and preserve reproducible baselines. | $0 |
| 2. Workflow transition | MedGemma and deterministic Python | Replace discharge components, implement radiology workflow states and temporal verification, create 10–20 initial histories, and test generation through review routing. | $0 |
| 3. Commercial pilot | MedGemma and Claude Sonnet | Use identical cases. Compare unsupported recommendations, evidence interpretations and model-specific errors. Record actual input and output tokens and charges. | $1–5 |
| 4. Refinement | Mainly MedGemma, selective Claude use | Address pilot failures, refine semantic and temporal verification, finalize escalation and lock the prompts, policies and evaluation cases for the official study. | $5–10 |
| 5. Official ICHI experiments | Claude Sonnet primary, MedGemma comparison, selected GPT validation | Evaluate a separate held-out set, compare baselines and ablate governance components. Report residual failures, uncertainty and resource use. | $40–85 |

These are project planning estimates in US dollars. Local compute cost is unmeasured. Original spending ranges are historical planning estimates. No further spending is authorized.

## Data boundaries

- The 65 development proposals informed the current verifier. Retain them for regression testing.
- [Local holdout A](local_holdout_protocol.md) uses the earlier local freeze. Its 20 histories support 40 paired fixed proposals. These records may inform later development after scoring. They are retired from confirmatory testing.
- The pilot can reuse disclosed cases for model comparisons. Separate generation quality from verifier quality by saving each generated proposal and evaluating governance variants on identical outputs.
- Keep the Phase 5 cases and their underlying templates separate from all development, pilot and local holdout cases. Freeze the study configuration after Phase 4 and obtain independent review of labels. Record disagreements and distinguish reviewer workload estimates from measured review performance.

## Scope of the local checkpoint

The local run tests verification of supplied recommendations. It does not test generation on new histories, demonstrate clinician performance or complete the end-to-end transition. The model receives synthetic current evidence and proposed text only. No patient data, external model or clinical action is involved.
