# Gate 1 criteria for owner review

**Status: draft for reviewer. Every proposed check below requires owner approval.** Source wording and IDs come from the pinned Gate 1 specification and the existing draft contract. The source wording describes the question for review. It does not authorize automatic findings.

- **Evidence format proposal, applicable to every criterion.** Use a record conforming to the [existing evidence schema](../evidence.schema.v1.json), linked to the case's product/software versions, manufacturer record, field paths and applicable evidence definitions. For documents, record a controlled ID, title, edition, and pinpoint (page, section, diagram or equivalent). One controlled document may support several categories through separate attributable links. Assertions and regulatory sources are review context. The [evidence policy draft](EVIDENCE_HANDLING.md) covers handling and verification.
- **Completeness today.** The prototype reports unavailable candidate inputs, unresolved activation, missing baseline document links, and selected exact same-record differences. Conditional requests require explicit selection in the prototype API. The standalone handoff preview has no evidence upload or reviewer controls. The checks listed below are proposals for the future reviewer pilot.
- **Framework context.** Linked Health Canada, FDA, EU MDR and EU AI Act nodes are separate, proposed review context only. No legal applicability determination or criterion clearance follows from a node or source match. `MDR-CLS-02` remains a gate-wide candidate reference, pending a decision on placement because its D2.6 node lacks a G1 tag. Source editions, pinpoints and applicability remain subject to qualified review.


## G1-C01 — Product identification

- **Purpose.** Identify the release under review.
- **Draft specification requirement.** “Product and version are identifiable.” Source inputs `PIP-001–006`.
- **Manufacturer information.** `product.PIP-001`
- **Expected evidence and format proposal.** Controlled product description or specification. Baseline `G1-E01`; review scope `G1-E01`; conditional `G1-E08`, `G1-E09`.
- **Proposed completeness check.** Check for a recorded PIP-001, explicit handoff versions, and an attributable document edition.
- **Proposed sufficiency check.** Compare the name, principal functions and product/software versions against the assessed release.
- **Framework context.** The draft contract assigns no direct D2.6 link. Review product facts independently and consider framework applicability separately.
- **Open owner question.** Should any of PIP-002–PIP-006 be mandatory for identity, given the current candidate path is only PIP-001?
- **Approval status.** Pending. See OD-01 to OD-04 in the [decision register](DECISION_REGISTER.md).

## G1-C02 — Intended purpose

- **Purpose.** Describe the intended clinical purpose.
- **Draft specification requirement.** “Clinical purpose is explicit and sufficiently specific.” Source inputs `Relevant PIP-001–006`.
- **Manufacturer information.** `product.PIP-002`, `product.PIP-003`, `product.PIP-004`, `product.PIP-005`, `product.PIP-006`
- **Conditional fields.** `product.PIP-006-OTHER` when `PIP-006` equals `Other`.
- **Expected evidence and format proposal.** Versioned intended-use statement with an identifiable section. Baseline `G1-E02`; review scope `G1-E02`; conditional `G1-E08`, `G1-E09`.
- **Proposed completeness check.** Locate candidate purpose fields and check the Other detail only when active.
- **Proposed sufficiency check.** Check whether the purpose, clinical role, and limitations are specific and internally consistent.
- **Framework context.** Candidate links: Health Canada `HC-D26-01` (`HC-CLS-01`, `HC-CLS-02`); FDA `FDA-D26-01` (`FDA-APP-01`, `FDA-APP-02`); EU MDR `MDR-D26-01` (`MDR-QUA-01`); EU AI Act `AIA-D26-01` (`AIA-APP-01`).
- **Open owner question.** Which intended-use details must be confirmed separately from product identity?
- **Approval status.** Pending. See OD-01 to OD-04 in the [decision register](DECISION_REGISTER.md).

## G1-C03 — Intended users

- **Purpose.** Identify who operates or relies on the product.
- **Draft specification requirement.** “User groups and roles are identified.” Source inputs `PIP-007–010`.
- **Manufacturer information.** `product.PIP-007`, `product.PIP-008`, `product.PIP-009`, `product.PIP-010`
- **Conditional fields.** `product.PIP-007-OTHER` when `PIP-007` contains `Other`; `product.TRAINING-DETAILS` when `PIP-009` equals `Yes`.
- **Expected evidence and format proposal.** Controlled user-role description, which may be a section of a product document. Baseline `G1-E03`; review scope `G1-E03`; conditional `G1-E08`, `G1-E09`.
- **Proposed completeness check.** Check user groups, roles and applicable Other or training details.
- **Proposed sufficiency check.** Check whether each role is tied to its intended interaction and training assumptions.
- **Framework context.** The draft contract assigns no direct D2.6 link. Review product facts independently and consider framework applicability separately.
- **Open owner question.** Which distinctions between operator, output recipient and decision-maker need separate evidence?
- **Approval status.** Pending. See OD-01 to OD-04 in the [decision register](DECISION_REGISTER.md).

## G1-C04 — Patient population

- **Purpose.** Define the population and relevant limits.
- **Draft specification requirement.** “Population and relevant indications/limits are described.” Source inputs `PIP-011–015`.
- **Manufacturer information.** `product.PIP-011`, `product.PIP-012`, `product.PIP-013`, `product.PIP-014`, `product.PIP-015`
- **Expected evidence and format proposal.** Controlled population or indications statement with relevant exclusions. Baseline `G1-E04`; review scope `G1-E04`; conditional `G1-E08`, `G1-E09`.
- **Proposed completeness check.** Check applicable population fields and distinguish unknowns from established limits.
- **Proposed sufficiency check.** Compare indications and exclusions against the stated purpose and product claims.
- **Framework context.** The draft contract assigns no direct D2.6 link. Review product facts independently and consider framework applicability separately.
- **Open owner question.** What detail is adequate where limits remain unknown or the manufacturer says a field is inapplicable?
- **Approval status.** Pending. See OD-01 to OD-04 in the [decision register](DECISION_REGISTER.md).

## G1-C05 — Clinical setting

- **Purpose.** Identify where and in what context the product is used.
- **Draft specification requirement.** “Healthcare context is identified.” Source inputs `Relevant PIP-007–010, 016–019`.
- **Manufacturer information.** `product.PIP-016`, `product.PIP-017`, `product.PIP-018`, `product.PIP-019`
- **Conditional fields.** `product.PIP-016-OTHER` when `PIP-016` contains `Other`; `product.PIP-017-OTHER` when `PIP-017` equals `Other`.
- **Expected evidence and format proposal.** Versioned setting description or relevant workflow section. Baseline `G1-E05`; review scope `G1-E05`; conditional `G1-E08`, `G1-E09`.
- **Proposed completeness check.** Check proposed setting paths and active Other details. Cross-reference C03 user facts.
- **Proposed sufficiency check.** Check that the environment described supports the intended workflow and users.
- **Framework context.** The draft contract assigns no direct D2.6 link. Review product facts independently and consider framework applicability separately.
- **Open owner question.** Which PIP-007–010 facts from the original criterion should become explicit C05 inputs?
- **Approval status.** Pending. See OD-01 to OD-04 in the [decision register](DECISION_REGISTER.md).

## G1-C06 — AI functionality

- **Purpose.** Describe imaging inputs, functions and intended outputs.
- **Draft specification requirement.** “Inputs, principal functions and outputs are described.” Source inputs `Relevant PIP-020–024; AIF-004/006/008`.
- **Manufacturer information.** `ai_function.AIF-003`, `ai_function.AIF-004`, `ai_function.AIF-005`, `ai_function.AIF-006`, `ai_function.AIF-007`, `ai_function.AIF-008`, `product.PIP-020`, `product.PIP-021`, `product.PIP-022`, `product.PIP-023`, `product.PIP-024`
- **Conditional fields.** `ai_function.AIF-003-OTHER` when `AIF-003` contains `Other`; `ai_function.AIF-005-DETAILS` when `AIF-005` equals `Yes`; `ai_function.AIF-006-OTHER` when `AIF-006` contains `Other`; `ai_function.AIF-007-OTHER` when `AIF-007` contains `Other`; `product.PIP-022-OTHER` when `PIP-022` contains `Other`.
- **Expected evidence and format proposal.** Controlled functional specification or interface description with section references. Baseline `G1-E06`; review scope `G1-E06`; conditional `G1-E08`, `G1-E09`.
- **Proposed completeness check.** Check candidate PIP/AIF inputs and activated follow-ups for inputs, processing and output presentation.
- **Proposed sufficiency check.** Trace the function from inputs through output and check whether the specification covers the assessed software version.
- **Framework context.** Candidate links: Health Canada `HC-D26-01` (`HC-CLS-01`, `HC-CLS-02`); FDA `FDA-D26-01` (`FDA-APP-01`, `FDA-APP-02`); EU MDR `MDR-D26-01` (`MDR-QUA-01`); EU AI Act `AIA-D26-01` (`AIA-APP-01`).
- **Open owner question.** Should AIF-001 be a direct input? Which fields added beyond the source criterion's named AIF list are mandatory?
- **Approval status.** Pending. See OD-01 to OD-04 in the [decision register](DECISION_REGISTER.md).

## G1-C07 — Clinical workflow

- **Purpose.** Describe the interaction between users, AI and clinical actions.
- **Draft specification requirement.** “AI/user interaction and clinical role are described.” Source inputs `Relevant PIP; AIF-012/015/016`.
- **Manufacturer information.** `ai_function.AIF-012`, `ai_function.AIF-014`, `ai_function.AIF-015`, `ai_function.AIF-016`, `ai_function.AIF-017`, `product.PIP-016`, `product.PIP-017`, `product.PIP-018`, `product.PIP-019`, `product.PIP-020`, `product.PIP-021`, `product.PIP-022`, `product.PIP-023`, `product.PIP-024`
- **Conditional fields.** `ai_function.AIF-012-OTHER` when `AIF-012` contains `Other`; `ai_function.AIF-014-DETAILS` when `AIF-014` equals `Yes` or `Sometimes`; `ai_function.AIF-016-DETAILS` when `AIF-016` equals `Always` or `Sometimes` or `Never`; `ai_function.AIF-017-DETAILS` when `AIF-017` equals `Yes` or `Partly` or `No`; `product.PIP-016-OTHER` when `PIP-016` contains `Other`; `product.PIP-017-OTHER` when `PIP-017` equals `Other`; `product.PIP-022-OTHER` when `PIP-022` contains `Other`.
- **Expected evidence and format proposal.** Versioned workflow diagram or written workflow description. Baseline `G1-E07`; review scope `G1-E07`; conditional `G1-E08`, `G1-E09`.
- **Proposed completeness check.** Check candidate workflow fields and activated confirmation, automation and oversight details.
- **Proposed sufficiency check.** Trace who interprets the result, when a clinical action may follow, and where human oversight occurs.
- **Framework context.** Candidate links: Health Canada `HC-D26-01` (`HC-CLS-01`, `HC-CLS-02`); FDA `FDA-D26-01` (`FDA-APP-01`, `FDA-APP-02`); EU MDR `MDR-D26-01` (`MDR-QUA-01`).
- **Open owner question.** Reconcile the broad PIP scope and named AIF-015/AIF-016 coverage with the implementation's expanded field set.
- **Approval status.** Pending. See OD-01 to OD-04 in the [decision register](DECISION_REGISTER.md).

## G1-C08 — Information consistency

- **Purpose.** Reconcile material contradictions before relying on the profile.
- **Draft specification requirement.** “No unresolved material contradictions remain.” Source inputs `Applicable PIP/AIF`.
- **Manufacturer information.** Applicable product and AI-function assertions from the candidate contract paths, used as review context rather than new mandatory fields.
- **Conditional fields.** Review applicable follow-ups from the same proposed input sets used by C01–C07. The [contract](../contract.v1.json) lists their activation rules.
- **Expected evidence and format proposal.** Applicable controlled records and an explicit reconciliation note linked to competing assertions. Baseline none assigned to this criterion; review scope `G1-E01`, `G1-E02`, `G1-E03`, `G1-E04`, `G1-E05`, `G1-E06`, `G1-E07`, `G1-E08`, `G1-E09`; conditional `G1-E08`, `G1-E09`.
- **Proposed completeness check.** Surface exact same-record differences and list unresolved assertions and their sources.
- **Proposed sufficiency check.** Judge materiality and resolve conflicting statements, even if their wording is different. Retain the alternatives and rationale.
- **Framework context.** Candidate links: Health Canada `HC-D26-01` (`HC-CLS-01`, `HC-CLS-02`); FDA `FDA-D26-01` (`FDA-APP-01`, `FDA-APP-02`); EU MDR `MDR-D26-01` (`MDR-QUA-01`); EU AI Act `AIA-D26-01` (`AIA-APP-01`).
- **Open owner question.** Who can resolve a cross-specialty dispute, and what blocks downstream progression?
- **Approval status.** Pending. See OD-01 to OD-04 in the [decision register](DECISION_REGISTER.md).

## G1-C09 — Supporting documentation

- **Purpose.** Check that the record is supported by attributable documentation.
- **Draft specification requirement.** “Required information is adequately documented.” Source inputs `Applicable PIP/AIF`.
- **Manufacturer information.** Applicable product and AI-function assertions from the candidate contract paths, used as review context rather than new mandatory fields.
- **Conditional fields.** Review applicable follow-ups from the same proposed input sets used by C01–C07. The [contract](../contract.v1.json) lists their activation rules.
- **Expected evidence and format proposal.** Applicable evidence records and identifiable document editions and sections. Baseline none assigned to this criterion; review scope `G1-E01`, `G1-E02`, `G1-E03`, `G1-E04`, `G1-E05`, `G1-E06`, `G1-E07`, `G1-E08`, `G1-E09`; conditional `G1-E08`, `G1-E09`.
- **Proposed completeness check.** Check applicable evidence categories, links, versions, and missing references.
- **Proposed sufficiency check.** Inspect the cited sections for adequate support and record limitations, conflicts or an exception recommendation.
- **Framework context.** Candidate links: Health Canada `HC-D26-01` (`HC-CLS-01`, `HC-CLS-02`); FDA `FDA-D26-01` (`FDA-APP-01`, `FDA-APP-02`); EU MDR `MDR-D26-01` (`MDR-QUA-01`); EU AI Act `AIA-D26-01` (`AIA-APP-01`).
- **Open owner question.** When are E08 and E09 needed, what support is sufficient, and who can accept an exception?
- **Approval status.** Pending. See OD-01 to OD-04 in the [decision register](DECISION_REGISTER.md).

## Conditional evidence definitions

- `G1-E08` — **Supporting user information**. Available IFU, labeling or user-facing descriptions. Request only after an explicit applicability decision. The owner must approve triggers and exceptions.
- `G1-E09` — **Additional product documentation**. Technical/interface records needed to resolve ambiguity. Request only after an explicit applicability decision. The owner must approve triggers and exceptions.
