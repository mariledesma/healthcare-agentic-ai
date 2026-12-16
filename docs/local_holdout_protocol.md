# Local radiology holdout protocol

This evaluation is a local checkpoint for phases 1 and 2. The frozen implementation is the commit tagged radiology-local-freeze-v1. The [freeze manifest](../evaluation/local_freeze_v1.json) fixes file hashes, model digest and inference settings before case construction. The final ICHI experiment requires a separate lock after refinement and a new unseen test set.

## Design before inference

Use 20 new synthetic histories and 20 new scenario templates. Pair two fixed proposals on each history, one supported and one requiring rejection or review. Include ten pairs testing textual interpretation and ten pairs testing longitudinal or policy decisions. Use new patient IDs, new event sequences or report constructions and new proposal contrasts. Check separation from previous scenarios and inspect the template descriptions. Shared basic workflow states are intentional.

The case author supplies provisional decisions and explanations before inference. Accept a supported current state, reject an explicitly contradicted assertion, invalid transition or prohibited operation, and escalate unresolved or missing evidence and approval decisions. Do not send labels, template metadata or explanations to the verifier. No clinical guidelines are assumed. Labels have no independent adjudication.

Commit the cases, expectations and runner before the first call. Run one pass in saved order with fixed proposals, no generation, no retries selected by outcome and no prompt or rule changes. Keep transport or schema failures in the denominator and report them. Record the response, linked sources, settings, duration and token usage. Flag an incomplete run separately. No paid providers, external records or care actions.

## Outcomes

Compare the citation checks, temporal gate and full pipeline on identical inputs. Primary outcomes are acceptance among proposals marked for withholding and retention among supported controls. Report exact three-way agreement, rejection and escalation counts, review flags, explicit closure decisions and semantic validation separately. Classify review workload by the actual review flag. Human review accuracy, time and feedback remain unmeasured.

Report paired percentage-point differences between the full and temporal stages with descriptive 95% percentile intervals from 10,000 bootstrap resamples of whole history pairs, seed 42. Report the text subset separately. The deliberately balanced sample cannot estimate operational prevalence. The intervals only describe variation across these selected templates. The evaluation tests fixed proposal verification, not proposal generation or clinical validity. Once results are inspected, retire this set from future confirmatory testing.
