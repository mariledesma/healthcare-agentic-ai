# Synthetic radiology case contract v1

See `data/radiology/complete.json` and `scheduled_not_closed.json` for executable examples. This schema encodes research workflow assertions, not clinical follow-up guidelines.

Case fields: `schema_version=radiology-case-v1`, safe case/patient/finding identifiers, `data_origin=independent_synthetic`, timezone-qualified `as_of`, and an events list. One finding and one report-version lineage are modeled per case. Multi-finding patients require separate cases with a shared base-patient grouping for split control.

Every event has a unique `event_id`, `kind`, `finding_id`, `source_id`, `occurred_at`, and `recorded_at`. Events recorded after the evaluation cutoff are unavailable even if their stated occurrence is earlier. All timestamps require offsets. `scheduled` records when scheduling occurred, not the future examination appointment time.

Reports supply positive integer `version` and preserved `text`; event references use the report event ID in `report_id`. Recommendations, orders, scheduling, performance and reviews reference the current report. Examination events link with `exam_id`; a review additionally cites `performed_event_id` and a reviewer role. Role strings are synthetic assertions, not authenticated identities. In this conservative first version any amendment invalidates the prior chain, even if a clinician might determine it has no bearing on the finding.

Use `assertion_status=unconfirmed` for uncertain outside-network evidence, and `conflicts_with` to explicitly declare conflicts. The structural gate relies on explicit conflict markers and version checks. The optional semantic stage also checks selected contradictions in current report prose. The verifier does not infer follow-up intervals, clinical importance or treatment from report text.

A proposal provides `finding_id`, `target_state`, and `evidence_ids`. It must cite the complete supporting chain. Free-text rationale is retained. With semantic verification enabled, a local model judges the entire rationale and each atomic claim; deterministic checks enforce citation validity and coverage. This is fallible model-assisted support assessment, not a proof of entailment. Requested execution operations are rejected. `accept` means only that a structured state assertion is supported; no state mutation, care action, notification or clinical approval occurs.

For later annotation, `radiology-study-v1` cases contain `case_id`, `base_patient_id`, `split`, `record`, and saved `runs` with unique `run_id`, `proposals` and positional `labels`. Each label includes supported/unsupported status and explanation. Variants from the same base patient cannot cross development/test splits. This adapter is preparatory infrastructure; no human results exist yet.
