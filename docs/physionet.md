# External evidence protocol · December 21, 2026

Only public documentation and invented fixtures were used. The adapter is an isolated offline staging layer. It cannot invoke a model or execute a transition. The existing synthetic verifier requires known occurrence, availability, authorization and identity. Do not fill those fields from guesses to pass its input checks.

## Feasibility

The project landing pages returned these versions. No newer release surfaced in this check. The first seven list credentialed access and the PhysioNet Credentialed Health Data License 1.5.0. Check each project's current DUA, required training and local institutional authorization before use. Restricted file sizes were unavailable in public listings. Check the authorized manifest and free space before transfer. Stream the selected compressed files in place and budget separately for secure outputs and backups. No supplementary downloads are needed.

| Release and source | Evidence and constraints | Storage scope |
|---|---|---|
| [Note 2.2](https://physionet.org/content/mimic-iv-note/2.2/) | Report text, addenda and discharge context. Incomplete longitudinal follow-up | Two compressed radiology tables |
| [Core 3.1](https://physionet.org/content/mimiciv/3.1/) | Hospital orders and admission context. No guarantee of external completion | One compressed POE table for inventory |
| [RadNLI 1.0.0](https://physionet.org/content/radnli-report-inference/1.0.0/) | Independently annotated sentence inference, separate dev/test. No workflow trajectory | Two JSONL files |
| [RadGraph2](https://physionet.org/content/radgraph2-radiology-reports/1.0.0/) | Finding relations and temporal changes. Separate human and automatic annotations | Defer report graphs |
| [CEKG](https://physionet.org/content/mimic-iv-ext-cekg/1.0.0/) | Process and object relationships for care pathways. Independent finding authorization remains necessary | Defer graph export |
| [ED 2.2](https://physionet.org/content/mimic-iv-ed/2.2/) | ED context and stay times, limited subsequent care | Defer ED tables |
| [FHIR 2.1](https://physionet.org/content/mimic-iv-fhir/2.1/) | Resource representation based on older core data. Avoid assuming 3.1 equivalence | Defer resource bundles |
| [Demo 2.2](https://physionet.org/content/mimic-iv-demo/2.2/) | Open under its license, structural smoke testing only | 15.5 MB uncompressed |

Note and core have different release windows. Audit subject and encounter overlap, missing IDs and unmatched records before linking. Use subject_id first, then hadm_id when available. Keep cross-encounter uncertainty. Patient-specific date shifts preclude cross-patient calendar inference. Never join RadNLI pairs to these histories.

## Human-run offline procedure

Complete PhysioNet credentialing, required CITI training and each agreement yourself. Obtain institutional approval for the machine, storage, personnel and model. Use a private encrypted nonsynced volume. Disable network inference, telemetry, online backups, shell tracing and external logs. Keep all derivatives including summaries under access controls pending disclosure review. Do not paste data or error traces into chats. Follow [PhysioNet guidance](https://physionet.org/news/post/llm-responsible-use/) and [catalog](https://physionet.org/about/database/). Directory permission checks cannot verify encryption, cloud sync or legal authority.

Run from an independent local terminal only after approval. Replace the volume with your approved mount. Python 3.11+ standard library suffices. Use a fresh protected directory per run. Avoid duplicates by using an approved local storage plan.

```sh
cd ~/Documents/healthcare-agentic-ai-radiology
umask 077
R=/Volumes/ApprovedEncrypted/radiology-run01
mkdir -m 700 "$R"
df -h "$R"
```

Place only authorized files directly in R. For A obtain radnli_dev_v1.jsonl and later radnli_test_v1.jsonl. For B obtain note/radiology.csv.gz, note/radiology_detail.csv.gz and hosp/poe.csv.gz. Retain release and checksum manifests privately. Supply subjects.txt with one selected numeric subject ID per line. Set CUTOFF to the patient-specific shifted timestamp for an as-of analysis. Use a single subject per invocation for different cutoffs. A common cutoff across multiple subjects is only for technical checks.

```sh
python3 -m research.clinical_local "$R" prepare --authorized-local --split dev
python3 -m research.radnli_local "$R" --authorized-local --split dev
python3 -m research.clinical_local "$R" score --authorized-local --split dev
python3 -m research.clinical_local "$R" history --authorized-local --cutoff "${CUTOFF:?set YYYY-MM-DD HH:MM:SS}"
```

### A · RQ1 and model-specific semantic errors

Prepared JSON arrays contain pair_id, premise and hypothesis only. Each prediction line must contain pair_id, split and prediction. Use entailment, contradiction or neutral for supported, explicitly opposed or undetermined respectively. The latter approximates insufficient evidence. Multi-source conflict and supersession require separate tests. Freeze the local inference prompt, version, decoding and verification rule on dev before replacing dev with test in both commands. The generator is implemented. An independent semantic verifier comparison remains pending. Use matched predictions and a separate run directory per system.

Accuracy uses all gold pairs. Rows are gold and columns predicted. Missing and invalid predictions count against recall. Precision uses predictions per class, recall uses gold per class, F1 uses twice correct divided by gold plus predicted. Macro F1 averages three classes when present. Neutral-to-contradiction uses all neutral pairs. False release uses all non-entailments. False rejection counts explicit negative or neutral predictions among entailments. Report invalid outputs separately. Group reversed sentence pairs for uncertainty.

### B · RQ2 and reference feasibility for RQ3

Before outcomes, select 30 unique patients by ascending SHA256 of a fixed study seed plus subject ID among reports with both a potential incidental finding and explicit follow-up wording. Use the first eligible report by storage time, retain ambiguous matches and record exclusions. Audit unscreened reports separately for vocabulary misses. Selection and annotation are manual local steps. Compare index and 90-day snapshots. Record censoring and ascertainment limits. Use existing annotations where available and label any investigator-only characterization as exploratory. Confirm applicable secondary-use requirements before access. Measure observable events per eligible history, paired valid clocks per report, unresolved linkage per candidate and adjudicable outcomes per claim. Missing follow-up remains unknown.

[Note dictionary](https://mimic.mit.edu/docs/iv/modules/note/radiology.html) · [Detail fields](https://mimic.mit.edu/docs/iv/modules/note/radiology_detail.html) · [Hospital dictionary](https://mimic.mit.edu/docs/iv/modules/hosp/poe.html)

| Event | Evidence tier and mapping |
|---|---|
| DOCUMENTED | Direct note_id, subject_id, hadm_id and note_type. Finding requires semantic span adjudication |
| RECOMMENDED | Semantic radiology.text or discharge.text including conditionality, interval and target |
| ACKNOWLEDGED | Usually unavailable. Explicit linked acknowledgment required |
| ASSIGNED | Partial provider.provider_id or discharge_detail field_name and field_value. Require explicit accepted responsibility |
| ORDERED | Direct poe_id, ordertime, order_type, transaction_type and order_provider_id with poe_detail attributes. Verify cancellation and target separately |
| SCHEDULED | Usually unavailable. Future plans provide indirect evidence only |
| PERFORMED | Partial exam_name, CPT metadata, procedures_icd.chartdate/icd_code and hcpcsevents.chartdate/hcpcs_cd. Require matching acquisition evidence |
| REVIEWED | Semantic named review. labevents.labevent_id, itemid, charttime and storetime establish laboratory context only |
| CLOSED | Usually unavailable. Require linked resolution or justified alternative plus distinct authorized signoff |

patients.subject_id and admissions.hadm_id with admittime/dischtime delimit context. discharge and discharge_detail link on subject and note. None of these optional enrichment tables are ingested yet. POE is counted separately because ordertime alone cannot establish availability. Never pass retrospective inventory or quality counters into an earlier snapshot.

The loader streams gzip and retains selected notes in memory. It stores candidate character offsets and note IDs, leaving finding, exam and occurrence unresolved. charttime is charting and storetime a storage proxy. Both must parse in the native shifted clock, charting must precede or equal storage and storage must precede or equal cutoff. True clinician visibility is unknown. Detail metadata lacks an independent availability clock. Treat links as retrospective candidates. AR addenda use parent_note_id or inverse addendum_note_id. The adjudicate helper requires explicit local source annotations matching subject, finding, target, note and span. Only a later authorized scoped replacement retires a parent assertion. Opposed active assertions conflict. The helper covers documentation and recommendation only. Candidate terms miss paraphrases and split decimals. Full lineage validation, exam binding, roles and prospective availability need independent evaluation.

### C · RQ1–RQ5

Keep frozen synthetic Claude and MedGemma comparisons, replay and independent evaluation separate. The [Phase 4f results](phase4f_checkpoint.md) show route gains but zero incremental unsupported-release reduction on this sample. Test disputed prerequisites and tied ownership next.

[Parkland](https://pubmed.ncbi.nlm.nih.gov/42418605/) overlaps on recommendation detection. [Eminovic et al.](https://arxiv.org/abs/2611.11541) already address verification, chronology and follow-up states. [FHIR workflow](https://hl7.org/fhir/R4/workflow.html) separates requests, tasks and events. [Provenance](https://hl7.org/fhir/R4/provenance.html) and [TEO](https://pmc.ncbi.nlm.nih.gov/articles/PMC7647306/) cover provenance and temporal relations. RadGraph2 and CEKG further narrow representation claims. Test whether finding-specific evidence available at signoff, scoped amendment effects and dependency conflicts change permissible transitions. Score observable justification independently of routing. This is a proposed empirical extension with novelty and clinical utility still open.

### Local inference controls

Use a dedicated offline Ollama instance with cloud features disabled and approved private logging and storage. Verify medgemma1.5:4b is installed locally with digest prefix 433252621ab1. The adapter uses fixed numeric loopback, no proxy, no automatic pulls and one attempt per pair. Network isolation and daemon configuration require operator verification. Inputs over 3000 serialized bytes stop the run. Preserve partial runs privately. Use a fresh private folder for repetitions. Keep inference metadata and raw predictions restricted. Verify scheduled counts against scored counts. Only after protocol freeze add --frozen-test to the inference command for split test. Never use test results for tuning.


### Optional preliminary local inventory

After authorization only, from the approved local environment, run `python -m research.secondary_check "$R" radnli` to check filenames and sizes without reading test content. Use `python -m research.secondary_check "$R" mimic --cutoff 2150-01-01T00:00:00` for a streaming schema and availability smoke check. The example shifted time is only for software testing. Choose within-patient cutoffs for analysis. Keep inventory outputs protected. They do not establish clinical completion. See [source register](solo_sources.md).
