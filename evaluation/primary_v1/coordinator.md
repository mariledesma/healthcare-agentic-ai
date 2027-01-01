# Coordinator instructions · 1.0

**Hold distribution.** Use the MTSU checklist first. Keep this file and the audit away from readers. The older 64-row forms and practice results are historical only. Do not mix rounds or packet versions.

1. Record privately the MTSU determination, faculty authorization, trained personnel, document versions, conditions and dates. Document conflicts, previous exposure, role and availability before assignment. Confirm approved storage and withdrawal procedure. Do not place names, human judgments or approvals in Git or chat.
2. After clearance, use two independent readers and a separate adjudicator. Each reader receives only their numbered ZIP in private_review/primary_v1, plus any approved study documents. Never forward both ZIPs or the folder. Use approved practice materials first. Confirm offline opening, navigation, export and reload. No shared answer discussions. Answer procedural questions consistently in writing. Any policy change requires a new version and appropriate review before resuming.
3. Collect final reader1.json and reader2.json privately in a separate approved directory. Record receipt and SHA-256 privately. Preserve both unchanged. Missing or withdrawn responses must remain documented. Do not fill gaps yourself. A neutral coordinator checks completeness without looking at system outputs.
4. On the approved offline machine only, with the assignment folder intact, run the following. Commands assume the project environment, ignored private_review directory and fresh output filenames. Set RETURNED to the approved directory containing the two returned files.

```sh
umask 077
python -m research.review_kit primary_v1/source "$RETURNED" primary_v1/round1-review.json
```

5. Record raw agreement, counts excluded and nominal unweighted Cohen kappa by axis before adjudication. Undefined kappa is not zero. Compare decisive ID sets and rationale conflicts separately, including any conflict hidden by agreement on the dropdowns. Have the adjudicator first assess the disputed chart in isolation. Then supply anonymized differences. No model IDs, system scores or developer answers. Require a ruling, source IDs and written reason for each issue. Preserve all disagreements and refusals. The review kit expects a private JSON object keyed by each unresolved issue ID with value and basis fields. Keep evidence IDs and independent first ratings in a separate private log. Do not infer a reference from a missing rating.

```sh
python -m research.review_kit primary_v1/source "$RETURNED" primary_v1/adjudicated.json "$RESOLUTIONS"
```

6. If there are no issues, the first report contains labels. Otherwise require the second report to contain labels and no unresolved keys. Verify source outcomes using research.primary_ready.expand on the labels in approved offline infrastructure. Any inconsistent or unevaluable state blocks the planned freeze. Address unresolved items with a dated deviation before inference. Never change labels in response to performance. Material evidence-set disagreements require a written resolution even if they do not change route. The software does not adjudicate free text.
7. For proposal round give each reader a newly randomized packet through research.review_kit.create with stage proposal. One original proposal per evaluable snapshot. Keep the stimulus order different, remove all provider labels and traces and check prose for identity leakage. Keep source decisions unavailable. Include the full cutoff chart and the unedited action, evidence label, cited IDs and explanation. Never attach original prose to a changed veto. Cases with no output stay in the failure ledger. Apply the same private review procedure. Check institutional amendment requirements first.

## Second-round reader addendum

Rate the chart independently using the source guide. Rate the displayed decision independently of its explanation. Select yes for citations only when cited records exist and jointly justify the decisive facts. Score timing and event interpretation on what the explanation actually states. Select yes for justification only when its factual assertions and reasoning follow from the supplied evidence. A valid description can accompany an incorrect route. An appropriate route may have a false explanation. Use missing for absent content and unevaluable if validity cannot be decided. Never infer internal reasoning. Explain the decisive discrepancy and list source IDs. Do not consult your previous answers.

## Private signoff fields

Record version, date, personnel role, clearance reference, training status, consent or agreement path, storage approval, input digest, return hashes, unresolved count, exclusions, evidence resolutions, version changes and faculty signature. Keep this log private. Before locking, confirm no earlier case-specific model tuning, no reviewer access to author expectations, no controller access to the linkage table, and that proposed report wording accurately describes shared baselines.
