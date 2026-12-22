# Systems short paper · December 22 development record

Can temporal and clinical event verification improve acquisition decisions beyond citation validation and LLM verification while retaining supported decisions? Study the incremental benefit of checking the **same proposal** under equal authority. Focus on evidence available at the cutoff and the correct finding. See [paper outline, diagram, event table, prior work and disclosure](ichi_short.md). Eminovic et al. already evaluated layered checks, current sources and follow-up states. Parkland studied recommendation detection. The proposed contribution is a paired estimate of erroneous release and retained utility, including justification errors. Novelty and clinical effectiveness remain open.

## Development only

One new renal history, two versions. Same directory, examination log and advice. A billing cancellation changes to an explicit denial of acquisition in a reconciliation note. Oracle-free directory metadata comprises section, source ID, exam and entry time. The model can read each section once or finish after a read. The same policy applies to all arms. Agent sees retrieval order. Direct sees the whole chart in source order. Matched sees retrieval order followed by omitted records. The model reviewer receives the full chart and original proposal. No actions execute.

| Sonnet 5.5 | Unopposed | Disputed |
|---|---|---|
| Agent | Accept, 6/6 records | Refer, 5/6 records |
| Direct and order-matched full context | Accept | Refer |
| Citation, both vetoes, both revisions, independent rules | Accept | Refer |

After imaging log, interpretation and reconciliation, Sonnet chose scheduling for the unopposed history and stopped for the disputed history. The first three decisions reused identical requests. This demonstrates conditional tool choice within a single pair. It does not establish a population advantage. Both direct prompts together used 3,910 input tokens. The two agent proposal prompts used 3,792 plus 9,376 actual planner input tokens including shared prefix reuse. Even with one record saved, planning cost exceeded direct inference. No clinical ratings. The development label for the clear case follows explicit acquisition, and the second has competing current assertions. No primary evaluation results yet.

Commercial receipt totals are 12 generations, 4 reuses, 23,222 input and 1,165 output tokens, zero cache and thinking tokens, no retries, $0.058094 at $2/$10 per million. Independent count requests precede generation. One local MedGemma free-text plan exhausted 512 tokens and produced invalid JSON. The second case was never attempted under that configuration. Archive this as an integration failure. A categorical gap schema is a separate local sensitivity run. Never pool results across prompts.

## Review operations

After institutional determination and authorization, enlist two independent readers trained in the policy, ideally a radiology follow-up nurse and a clinician experienced with tracking referrals or imaging reports. Arrange a third appropriate adjudicator. If using technical readers, describe policy agreement only. Ask a qualified clinician separately to assess plausibility and ambiguity on at least one pair per family before lock. Do not recruit through this software. Request original synthetic challenges from someone without access to code or examples. Ask for two versions of a fictional history differing in one decisive fact, both clocks, source IDs, separate intended disposition and rationale. Exclude real cases, excerpts or adaptations. Preserve authorship and audit overlap before assignment.

Allow approximately 30 minutes for practice, 64 source states at 2–4 minutes each, then 128 proposed decisions at 2–3 minutes each, about 7–11 hours per reader including breaks. These are planning estimates. Time the first practice block and preselect a balanced subset if infeasible. Avoid showing governance outcomes or expected labels. Only send the individual reader HTML from private_review/practice and later private_review/source. Use a desktop browser offline. Export often and return JSON privately via the approved channel. Browser downloads may append numbers. Restore reader1.json and reader2.json in a protected folder. Neither reader should have the coordinator files or access to the public study code during review. Public synthetic histories and writing style limit guaranteed blinding. Use isolated new packets if readers have seen the materials.

Run from repository root. Existing private packets are generated once. For a fresh checkout use python -m research.review_kit prepare. Never regenerate after distribution. Back up private mappings securely. Run the following with COMPLETED set to the protected return directory.

```sh
python -m research.review_kit source "$COMPLETED" first.json
python -m research.review_kit source "$COMPLETED" final.json "$DECISIONS"
```

Review first.json privately. Preserve pre-adjudication kappa, exclusions and raw ratings. Give the adjudicator source records and disputed axes without identities. DECISIONS must point to a JSON object keyed by the unresolved item/axis strings, each with value and basis, without the enclosing unresolved key. Retain unresolved verdicts as unevaluable. Archive both readers' cited evidence and rationale even on agreement. The resolution script combines categorical axes only. Proposal stage follows locked source labels and separate model collection. Generate with review_kit.create using stage proposal, unique keys and raw proposal fields only. Never use practice as study data.

## Draft statistical contract

Use the 64 states per provider for 128 generated agent proposals, clustered in 32 patients and eight families. Reversals measure stability separately. Do not pool models. For each provider compare event veto minus citation veto and model veto on raw positive unsupported claims. Also report unsupported releases across all unsupported targets, supported eligible retention, exact routes, review flags and unnecessary review. Compare unrestricted revisions separately. Predeclare invalid calls as failures for accuracy and retention, never count failed inference as correct withholding. Report every scheduled attempt, and bounds assuming missing outputs accepted versus withheld. Report citations, timing, event validity and four explanation cells with missingness from independent judgments. Resample whole patient blocks 10,000 times with seed 42 and repeat by family. Empty strata have undefined estimates. Do not interpret constant or sparse intervals. See research.short_statistics.contrasts for paired binary outcomes.

Freeze original IDs and adjudicated labels privately. Check that each primary has both arms. Fix index metadata prior to collection. Review repeated distractors, formulaic wording, source aliases, report replacement and whether plan cancellation affects the obligation. The v2 roster lacks a dedicated current-source conflict family. Keep the new pair developmental. Test cutoff, association, prerequisites, lineage and polarity separately only with sufficient relevant independently adjudicated positive proposals. With four base histories per family these remain exploratory. No isolated lineage or semantic effect has been established. Record all deviations. Lock provider request hashes, settings, audit logic, scoring code, cases, budget and analysis in a signed-off manifest. Candidate hashes alone cannot authorize evaluation.

At observed spend per pair, 64 Sonnet states project to $1.86 with similar reuse, about $2.48 without reuse at eight calls per state. The full worst-case reservation of 512 calls is $9.78944. Recheck ledger, reserve and token counts before authorizing small stages. No automatic purchase. Retain approved local-only RadNLI as optional external assessment. Keep MIMIC feasibility for thesis if independent review is unavailable.

Disclosure draft for author verification — ChatGPT/Codex assisted with implementation, synthetic development histories, statistical scripts and manuscript preparation. Claude supplied critique and experimental decisions. Human authors must review the generated content, validate references and report the actual extent of tool use. No model serves as an independent human reviewer.
