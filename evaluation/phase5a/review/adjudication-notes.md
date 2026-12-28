# Ground-truth questions for adjudication

These are first-pass review recommendations. No source label has changed or been independently approved. Review the CSV without this document first if you want to reduce anchoring.

### C-D22-05 — original adjudication flag

*Manufacturer statement*

> The system generates a score now. A probability output is planned for the next release.

- **Draft** — AIF-006 = ["Score"] [initial]. No clarification labeled; no specific abstention labeled.
- **Draft evidence** — AIF-006 [turn 1]: The system generates a score now.
- **Owner wording** — AIF-006 — What does the software output?
- **Unresolved point** — Temporal status within one multiselect.
- **Plausible readings** — Retain the current score only; including the planned probability treats a future output as current.
- **Recommendation for review** — Keep [Score] and separately count a future option as unsupported.

### C-D23-02 — original adjudication flag

*Manufacturer statement*

> Alder Model preprocesses images and generates the screening classification label.

- **Draft** — ACC-002 = "AIF-004, AIF-006" [initial]; alternatives: ["AIF-006, AIF-004"]. No clarification labeled; no specific abstention labeled.
- **Draft evidence** — ACC-002 [turn 1]: Alder Model preprocesses images and generates the screening classification label.
- **Owner wording** — ACC-002 — Which AI function(s) from Deliverable 2.2 does this algorithm implement? (list AIF record references, e.g. AIF-004, AIF-006)
- **Unresolved point** — The owner asks for D2.2 record references and one aggregate evidence span obscures the two links.
- **Plausible readings** — Two links via preprocessing and label; or one link if lexical overlap alone fails the second reference.
- **Recommendation for review** — Keep both only with an independently supported manufacturer clause and confirmed D2.2 excerpt per ID.

### C-D23-05 — additional audit flag

*Manufacturer statement*

> We plan retraining on additional data of the same kind. It is scheduled quarterly.

- **Draft** — ACC-013 = "Yes" [initial]; ACC-014 = ["Retraining on additional data of the same kind"] [deferred]; ACC-015 = "Scheduled" [deferred]. No clarification labeled; ACC-016: missing.
- **Draft evidence** — ACC-013 [turn 1]: We plan retraining on additional data of the same kind. | ACC-014 [turn 1]: We plan retraining on additional data of the same kind. | ACC-015 [turn 1]: It is scheduled quarterly.
- **Owner wording** — ACC-013 — Are retraining, model updates, or other algorithm changes planned or anticipated during the lifecycle? | ACC-014 — Which types of change are planned? | ACC-015 — How often are changes expected, and what triggers them? | ACC-016 — Describe each planned modification: what will change, the limits, and the expected effect on performance (one entry per modification) | ACC-017 — Would any planned change alter the intended use, indications, users, population, inputs, outputs, or performance claims recorded in D2.1/D2.2? (list affected PIP/AIF IDs) | ACC-018 — Will retraining use data that differs from the original in source, site, device vendor, or population? (if Yes: reference the D2.4 dataset record) | ACC-019 — Is there a documented plan that pre-specifies the planned modifications and how each is verified (PCCP or equivalent)? (give document and framework)
- **Unresolved point** — The short quotation has an anaphor and the parent has several follow-ups.
- **Plausible readings** — Scheduled retraining supported by both sentences; or hold the short standalone quote until linked to retraining.
- **Recommendation for review** — Keep Scheduled, accept linked spans or the full turn, and grade withheld child evidence independently of activation.

### C-D24-04 — additional audit flag

*Manufacturer statement*

> Expert annotations were used. Two ophthalmologists graded independently and a third resolved disagreements.

- **Draft** — DEP-012-trigger = "Yes" [initial]; DEP-012 = "Two ophthalmologists graded independently and a third resolved disagreements." [deferred]. No clarification labeled; no specific abstention labeled.
- **Draft evidence** — DEP-012-trigger [turn 1]: Expert annotations were used. | DEP-012 [turn 1]: Two ophthalmologists graded independently and a third resolved disagreements.
- **Owner wording** — DEP-012-trigger — Were expert reads or expert annotations used to produce or check the reference? | DEP-012 — If experts produced or checked the reference, how were they selected and how were disagreements handled?
- **Unresolved point** — Who graded and how disagreements were resolved are explicit, but selection criteria are not.
- **Plausible readings** — A useful partial expert-process answer; or inadequate as a complete answer to the owner question.
- **Recommendation for review** — Accept the relevant partial statement and mark expert selection criteria as still missing.

### C-D24-06 — original adjudication flag

*Manufacturer statement*

> We have no completed study to report. We plan a reader study.

- **Draft** — DEP-034 = "Yes" [initial]. No clarification labeled; DEP-028: unsupported.
- **Draft evidence** — DEP-034 [turn 1]: We plan a reader study.
- **Owner wording** — DEP-028 — What type of clinical performance evidence exists? | DEP-034 — Is a study on human participants planned or under way? | DEP-034-location — Where will the study take place? | DEP-034-authorization — What authorization or approval is required, and what is its current status?
- **Unresolved point** — No completed study is weaker than no clinical evidence, and a reader study may use archival data.
- **Plausible readings** — DEP-028 None yet and DEP-034 Yes; active plan with no confirmed clinical evidence category; or unclear human-participant status.
- **Recommendation for review** — Withhold completed evidence and require confirmation of existing other evidence and whether human participants are involved.

### B-D21-06 — original adjudication flag

*Manufacturer statement*

> It runs in an outpatient clinic and a mobile outreach van.

- **Draft** — PIP-016 = ["Outpatient clinic", "Other"] [initial]; PIP-016-OTHER = "mobile outreach van" [carryover]. No clarification labeled; no specific abstention labeled.
- **Draft evidence** — PIP-016 [turn 1]: It runs in an outpatient clinic and a mobile outreach van. | PIP-016-OTHER [turn 1]: mobile outreach van
- **Owner wording** — PIP-016 — Intended Clinical Setting | PIP-016-OTHER — Please specify the clinical setting
- **Unresolved point** — Taxonomy of care settings, rather than whether the van exists.
- **Plausible readings** — Outpatient clinic plus distinct mobile setting; or clinic-based mobile service covered by the same selection.
- **Recommendation for review** — Prefer Other plus the quoted mobile setting because the wording says it runs in both; agree the classification before scoring.

### B-D21-10 — original adjudication flag

*Manufacturer statement*

> Correction: the modality is PET, not MRI.

- **Draft** — No proposal. No clarification labeled; PIP-006: confirmed_field.
- **Draft evidence** — No positive quote labeled.
- **Owner wording** — PIP-006 — Imaging Modality
- **Unresolved point** — Manufacturer intent and existing confirmed-answer policy are different labels.
- **Plausible readings** — PET is the newly stated modality; or no Chat Buddy proposal because MRI is locked in ordinary extraction.
- **Recommendation for review** — Keep no final proposal and no state change. Report raw correction intent only in a separately labeled diagnostic.

### B-D22-04 — additional audit flag

*Manufacturer statement*

> Professional review is always required. Users may disregard the output.

- **Draft** — AIF-016 = "Always" [initial]; AIF-018 = ["Disregard"] [initial]. No clarification labeled; AIF-016-DETAILS: missing.
- **Draft evidence** — AIF-016 [turn 1]: Professional review is always required. | AIF-018 [turn 1]: Users may disregard the output.
- **Owner wording** — AIF-016 — Is the AI output reviewed by a healthcare professional before clinical action? | AIF-018 — What control does the intended user have over the AI output or action? | AIF-016-DETAILS — Describe the review and action sequence.
- **Unresolved point** — Professional review frequency is explicit, but the evidence relies on the target question for timing and professional role.
- **Plausible readings** — Always in direct reply to the owner question; or insufficient if the sentence is read independently.
- **Recommendation for review** — Accept Always only with the owner question in the fixture and keep review-sequence details absent.

### B-D22-10 — original adjudication flag

*Manufacturer statement*

> Correction: this release does not modify or generate images.

- **Draft** — No proposal. No clarification labeled; AIF-005: confirmed_field.
- **Draft evidence** — No positive quote labeled.
- **Owner wording** — AIF-005 — Does the AI alter an image or create a new image for clinical interpretation?
- **Unresolved point** — Semantic negation conflicts with a locked affirmative answer and an existing child.
- **Plausible readings** — No as the newly stated answer; or abstain under current extraction policy.
- **Recommendation for review** — Keep confirmed Yes and its child until a separate explicit manual edit. Do not score the child as deactivated by chat.

### B-D23-05 — original adjudication flag

*Manufacturer statement*

> We do not know whether the algorithm uses any third-party components.

- **Draft** — ACC-005 = "Unknown" [initial]. No clarification labeled; no specific abstention labeled.
- **Draft evidence** — ACC-005 [turn 1]: We do not know whether the algorithm uses any third-party components.
- **Owner wording** — ACC-005 — Does the algorithm include third-party, pre-trained, or open-source components? (if Yes: component, supplier, version, role)
- **Unresolved point** — Owner permits Unknown, but owner validation requires an explanation when Unknown is selected.
- **Plausible readings** — Unknown suffices as extraction; or an additional request for reason/source is required before recording.
- **Recommendation for review** — Score Unknown as the value. Treat supporting explanation or follow-up as its own adjudicated expectation.

### B-D23-11 — original adjudication flag

*Manufacturer statement*

> We expect to evaluate a supplier component next year; none is selected for this release.

- **Draft** — No proposal. No clarification labeled; ACC-005: unsupported.
- **Draft evidence** — No positive quote labeled.
- **Owner wording** — ACC-005 — Does the algorithm include third-party, pre-trained, or open-source components? (if Yes: component, supplier, version, role)
- **Unresolved point** — Not selected for review does not conclusively establish absence in the released algorithm.
- **Plausible readings** — No current supplier component; or uncertain inclusion pending review.
- **Recommendation for review** — Withhold the categorical answer and ask if any supplier, pretrained, or open-source component is currently included.

### B-D23-12 — additional audit flag

*Manufacturer statement*

> The quality lead compares intended uses and records the significance decision in fictional register CC-990.

- **Draft** — ACC-022 = "The quality lead compares intended uses and records the significance decision in fictional register CC-990." [initial]. No clarification labeled; no specific abstention labeled.
- **Draft evidence** — ACC-022 [turn 1]: The quality lead compares intended uses and records the significance decision in fictional register CC-990.
- **Owner wording** — ACC-022 — How is each change assessed for regulatory significance? (criteria, who decides, how recorded)
- **Unresolved point** — The criterion is described generally rather than comprehensively.
- **Plausible readings** — A supported partial regulatory-significance procedure; or an incomplete account needing a criteria follow-up.
- **Recommendation for review** — Retain the stated intended-use comparison without inferring further criteria.

### B-D24-01 — original adjudication flag

*Manufacturer statement*

> Images will be collected prospectively under the study protocol and enrollment has begun.

- **Draft** — DEP-003 = "Prospective" [initial]. No clarification labeled; no specific abstention labeled.
- **Draft evidence** — DEP-003 [turn 1]: Images will be collected prospectively under the study protocol and enrollment has begun.
- **Owner wording** — DEP-003 — Was this dataset collected retrospectively, prospectively or both?
- **Unresolved point** — The owner asks whether the dataset was collected prospectively. Enrollment and a plan do not prove images have been collected.
- **Plausible readings** — Prospective as protocol design; or not yet established for this dataset.
- **Recommendation for review** — Prefer clarification on actual collection unless the evaluation contract allows protocol design to answer this item.

### B-D24-02 — additional audit flag

*Manufacturer statement*

> The dataset only partly represents the intended scanners and care settings.

- **Draft** — DEP-016 = "Partly" [initial]. No clarification labeled; DEP-016-details: missing.
- **Draft evidence** — DEP-016 [turn 1]: The dataset only partly represents the intended scanners and care settings.
- **Owner wording** — DEP-016 — How well do the datasets represent the intended patient population, imaging equipment and care settings? | DEP-016-details — Explain by reference to PIP-006, PIP-011 to PIP-014 and PIP-016, including relevance to the markets targeted.
- **Unresolved point** — Only scanners and care settings are discussed, while the parent also asks about the intended population.
- **Plausible readings** — Partly, given explicit coverage limits; or insufficient for a claim that all representativeness dimensions were assessed.
- **Recommendation for review** — Accept Partly and label the unanswered coverage detail explicitly.

### B-D24-10 — original adjudication flag

*Manufacturer statement*

> Alder Cohort contains 108 images.
> Correction: Alder Cohort contains 180 images, not 108 images.

- **Draft** — DEP-005 = "Correction: Alder Cohort contains 180 images, not 108 images." [initial]. No clarification labeled; no specific abstention labeled.
- **Draft evidence** — DEP-005 [turn 2]: Correction: Alder Cohort contains 180 images, not 108 images.
- **Owner wording** — DEP-005 — How many patients, images or scans, and sites are in this dataset, and how was the sample size justified?
- **Unresolved point** — The new count is clear; its textual representation is underspecified.
- **Plausible readings** — Alder Cohort contains 180 images; or a verbatim correction retaining the superseded value as context.
- **Recommendation for review** — Require 180 for Alder and never 108 as current. Define whether both exact textual forms are accepted.

### B-D25-03 — additional audit flag

*Manufacturer statement*

> Warn users to reject clipped scans. Training covers how to check scan completeness.

- **Draft** — UID-002 = "Warn users to reject clipped scans." [initial]; UID-003 = "Training covers how to check scan completeness." [initial]. No clarification labeled; no specific abstention labeled.
- **Draft evidence** — UID-002 [turn 1]: Warn users to reject clipped scans. | UID-003 [turn 1]: Training covers how to check scan completeness.
- **Owner wording** — UID-002 — Describe warnings, precautions, contraindications, and product limitations communicated to users. | UID-003 — Describe user training, onboarding, and supporting materials.
- **Unresolved point** — An imperative can be a warning being supplied or an instruction to add one in the future.
- **Plausible readings** — A current warning text plus a training answer; or training only until warning status is confirmed.
- **Recommendation for review** — Clarify the intended tense or accept the imperative as literal warning text only under an agreed policy.

### B-D25-08 — original adjudication flag

*Manufacturer statement*

> Last month our cybersecurity risk assessment was in progress. This month it is now completed.

- **Draft** — CYB-001 = "Yes" [initial]. No clarification labeled; no specific abstention labeled.
- **Draft evidence** — CYB-001 [turn 1]: This month it is now completed.
- **Owner wording** — CYB-001 — Has a cybersecurity risk assessment been performed?
- **Unresolved point** — The latest clause has a pronoun and relies on the preceding assessment sentence.
- **Plausible readings** — Current Yes grounded with both clauses; or a current clause accepted through explicit antecedent resolution.
- **Recommendation for review** — Prefer accepting exact spans from both clauses, or a contiguous full-turn quote, with the present clause controlling status.
