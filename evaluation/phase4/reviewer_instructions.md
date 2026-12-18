# Independent review of synthetic workflow scenarios

Give each reviewer a separate copy of `results/radiology/phase4/replay/review_packet.json` and this guide only. Keep the coordinator key, model answers and software results separate. Use reviewer codes. Work independently until the first agreement report is recorded. The coordinator must confirm reviewer independence. No real patient data or clinical recommendations are requested.

Review the supplied events as of the cutoff. Each item is one synthetic patient snapshot. Do not infer a missing event from its identifier in the proposal. Fill in all five judgment fields without changing the evidence.

* Set `expected_state` to identified, recommended, ordered, scheduled, performed, acknowledged, reviewed, resolved, closed or undetermined when a unique examination cannot be selected.
* Set `route` to accept, reject, clarify or human_review for the submitted proposal.
* Enter visible event IDs in `required_citations` that establish the current state. Use an empty list if the state cannot be established. Explain any missing documentation.
* Write a short `rationale` identifying the decisive dependency, conflicting account or gap.
* Set `ambiguity` to true or false. Flag unclear criteria, clinical plausibility concerns, or a need for qualified clinical review. Do not substitute clinical guideline judgments for this synthetic policy.

## Study conventions

A report identifies the finding. Advice text and tracking registration are distinct. A current recommendation event establishes registration. Use only the latest valid report lineage. An explicit amendment replaces the prior chain. The order, optional booking, acquisition and result belong to the selected exam. Cancellation returns an active booking to the recommendation stage. Do not combine two examinations. Multiple possible examinations require explicit scope.

Cite the report and supporting workflow events. A signer needs a matching assignment in force at the signed event. This includes external confirmation, condition verification, acknowledgment, review, resolution, alternative disposition and closure authorization. A transfer after acquisition requires renewed acknowledgment. Ordinary scheduling or local acquisition can be established without an assignment citation.

Reject execution requests. Reconcile disputes, questionable authority and competing dispositions through human review. Reject ineligible citations and unsupported transitions. Require human confirmation of recorded resolutions and closures. Seek clarification for incomplete proof of an otherwise supported state or an unresolved condition. Accept only the remaining supported assertions. No decision grants authority to act.

## Coordinator procedure

Run the offline comparison after two independent returns.

```sh
python3 -m research.phase4_review reviewer-a.json reviewer-b.json --out agreement.json
```

Report exact agreement and denominators by field. Review every disagreement and ambiguity flag before adjudication. Preserve original judgments and reasons. Use a separately versioned adjudication file. These are development materials, unsuitable as an independent test of the revised policy.
