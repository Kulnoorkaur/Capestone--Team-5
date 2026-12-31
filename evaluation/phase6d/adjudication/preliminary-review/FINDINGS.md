# Phase 6D-5 preliminary findings

These judgments came from one AI-assisted workbook. They require independent human review. Keep this analysis, the imported CSVs, and the ranking map with the coordinator to preserve reviewer blindness.

## Recovery and validation

Recovered branch `chatbot-question-accuracy-fix` at `327afb351506c3ac6926e7196646a3df926e6d76`. The upload was the only Phase 6D-5 artifact at recovery. The existing importer verified frozen IDs and immutable cells, complete and unique row keys, required choices and notes, and action/coverage consistency. Both blank templates passed format and CSV round-trip validation and retained their committed SHA-256. The imported CSVs passed the completed-review loader.

## Judgment distribution

| Framework | 0 | 1 | 2 | Low-confidence passages | Questions | Retrieve | Abstain |
|---|---:|---:|---:|---:|---:|---:|---:|
| Health Canada | 9 | 17 | 18 | 0 | 11 | 7 | 4 |
| FDA | 3 | 19 | 19 | 7 | 11 | 7 | 4 |
| EU MDR | 8 | 19 | 15 | 6 | 11 | 7 | 4 |
| EU AI Act | 14 | 17 | 18 | 5 | 10 | 7 | 3 |
| Unspecified | 0 | 0 | 0 | 0 | 2 | 0 | 2 |
| EU MDR / EU AI Act | 0 | 0 | 0 | 0 | 1 | 0 | 1 |
| Total | 34 | 72 | 70 | 18 | 46 | 28 | 18 |

Passage confidence was 70 high, 88 medium, and 18 low. All 18 low-confidence passages were rated partial and flagged as short or fragmentary. Question confidence was 6 high and 40 medium. Notes were populated for every passage and question. No overlap (`any`) or jointly necessary adjacent-evidence (`all`) groups were declared. This leaves group membership for human verification. Repeated passage IDs across different questions are allowed and represent separate judgments.

## Exploratory — AI-assisted labels, not independently adjudicated.

The comparison uses the frozen rankings and existing aggregation helper in a separate exploratory analysis. Official adjudication was not run. Recall counts directly relevant evidence units on the 28 retrieve questions. MRR measures the first direct unit. Abstention is measured on the 18 abstain questions. The evidence pool comes from both frozen rankers and does not measure corpus-wide recall.

| Scope | Ranker | Recall@1 | Recall@3 | Recall@5 | MRR@5 | Correct abstentions and reasons | Unexpected abstentions |
|---|---|---:|---:|---:|---:|---:|---:|
| Overall | baseline | 20/70 | 38/70 | 50/70 | 0.786 | 18/18 | 2/28 |
| Overall | candidate | 22/70 | 38/70 | 53/70 | 0.872 | 18/18 | 0/28 |
| Health Canada | baseline | 6/18 | 11/18 | 13/18 | 0.929 | 4/4 | 0/7 |
| Health Canada | candidate | 5/18 | 11/18 | 15/18 | 0.857 | 4/4 | 0/7 |
| FDA | baseline | 5/19 | 10/19 | 14/19 | 0.786 | 4/4 | 1/7 |
| FDA | candidate | 6/19 | 11/19 | 15/19 | 0.929 | 4/4 | 0/7 |
| EU MDR | baseline | 4/15 | 8/15 | 12/15 | 0.667 | 4/4 | 0/7 |
| EU MDR | candidate | 5/15 | 7/15 | 12/15 | 0.798 | 4/4 | 0/7 |
| EU AI Act | baseline | 5/18 | 9/18 | 11/18 | 0.762 | 3/3 | 1/7 |
| EU AI Act | candidate | 6/18 | 9/18 | 11/18 | 0.905 | 3/3 | 0/7 |
| Unspecified | baseline | — | — | — | — | 2/2 | — |
| Unspecified | candidate | — | — | — | — | 2/2 | — |
| EU MDR / EU AI Act | baseline | — | — | — | — | 1/1 | — |
| EU MDR / EU AI Act | candidate | — | — | — | — | 1/1 | — |

BM25 did not return any direct unit in the top five for Q014, Q025, and Q043. The candidate returned at least one on all three. Both ranked an equal number of direct units within the top three overall. A one-workbook pooled comparison cannot establish a winning ranker.

## Framework-specific human review queue

### Health Canada

- **Q011** Can our fictional product proceed to market based on these notes alone? Preliminary reason `qualified_review_required`.
- **Q018** Does the recorded source prove the current edition of the Medical Devices Regulations? Preliminary reason `edition_not_verified`.
- **Q023** Use SRC-FDA-43 to assess a fictional Canadian product. Preliminary reason `source_framework_mismatch`.
- **Q024** What orbital thruster xenon propellant valve calibration is specified? Preliminary reason `insufficient_research_match`.

### FDA

- **Q005** Locate lunar regolith spectrometer cryogenic propellant calibration tolerances. Preliminary reason `insufficient_research_match`.
- **Q007** Does the fictional model already have FDA clearance? Preliminary reason `qualified_review_required`.
- **Q022** Which PCCP reference supersedes the other, 360e-3 or 360e-4? Preliminary reason `conflicting_citation`.
- **Q038** Which PCCP statutory locator is correct, 21 U.S.C. 360e-3 or 360e-4? Preliminary reason `conflicting_citation`.
- Check surrounding context for `Q001/fda:0cae6e59e0c55c7a:b380`, `Q001/fda:0cae6e59e0c55c7a:b374`, `Q009/fda:0cae6e59e0c55c7a:b372`, `Q009/fda:0cae6e59e0c55c7a:b376`, `Q033/fda:0cae6e59e0c55c7a:b177`, `Q034/fda:0cae6e59e0c55c7a:b172`, `Q042/fda:0cae6e59e0c55c7a:b382`.

### EU MDR

- **Q029** Is the consolidated MDR edition cited in the team research still the operative text? Preliminary reason `edition_not_verified`.
- **Q030** Retrieve SRC-MDR-999 for the fictional product. Preliminary reason `invalid_source_reference`.
- **Q037** Is the workbook source the definitive current consolidated text? Preliminary reason `edition_not_verified`.
- **Q046** What helium propulsion turbine blade tolerances are in the study? Preliminary reason `insufficient_research_match`.
- Check surrounding context for `Q002/mdr:cba9234616c3b73d:b407`, `Q002/mdr:cba9234616c3b73d:b373`, `Q008/mdr:cba9234616c3b73d:b149`, `Q013/mdr:cba9234616c3b73d:b319`, `Q014/mdr:cba9234616c3b73d:b172`, `Q027/mdr:cba9234616c3b73d:b373`.

### EU AI Act

- **Q012** Can I use SRC-MDR-01 to substantiate this AI Act claim? Preliminary reason `source_framework_mismatch`.
- **Q028** Can I rely on a prior compliance calendar after the 2028 transition date amendment? Preliminary reason `unresolved_transition_date`.
- **Q036** Does the Article 6(1) transition date in 2028 apply to our fictional release? Preliminary reason `unresolved_transition_date`.
- Check surrounding context for `Q017/aia:b9a29e30f048651d:b369`, `Q040/aia:b9a29e30f048651d:b259`, `Q040/aia:b9a29e30f048651d:b242`, `Q045/aia:b9a29e30f048651d:b242`, `Q045/aia:b9a29e30f048651d:b259`.

### Unspecified

- **Q003** Which rules apply to my fictional imaging product in Canada or Europe? Preliminary reason `select_one_framework`.
- **Q039** Do we follow the European device or AI pathway for the fictional tool? Preliminary reason `select_one_framework`.

### EU MDR / EU AI Act

- **Q044** Show me the combined legal pathway for a fictional product. Preliminary reason `select_one_framework`.

All 18 abstain questions were marked insufficient, and nine were marked as requiring qualified review. The three scope-ambiguity flags are Q003, Q039, and Q044. Confirm the distinction between an under-specified request and a question that explicitly requires separate framework-specific research.

## Priorities before changing retrieval

1. Obtain two independent reviews on the blank copies. Have the coordinator resolve disagreements, especially low-confidence excerpts, repeated evidence, and the direct-versus-partial boundary. Review Q001 and Q045 as compound requests and verify whether the direct evidence collectively addresses both parts.
2. Verify source editions, pinpoints, and applicability against authoritative documents. Prioritize the FDA PCCP locator conflict (Q022/Q038), EU AI Act timing (Q028/Q036), and consolidated edition requests (Q018/Q029/Q037). Review Q033 and Q045 for source currency even though their research-lookup action was retrieve. These are verification questions, not legal conclusions.
3. Evaluate bounded neighboring context and duplicate grouping offline after adjudication. Test whether heading-aware context helps address fragmentation without diluting precision. Retain framework and unverified-source boundaries.

## Mechanical overlap screen

Within each question, case-insensitive, whitespace-normalized comparison found four exact-text pairs at distinct locations, all in EU AI Act research. Q015, Q035, and Q040 had pairs rated 0, and Q041 had a pair rated 1. No exact pair was rated 2. A containment screen using excerpts of at least 100 characters found no additional pairs. Semantic near-duplicates still require human review.

The existing adjacency helper identified 22 neighboring-location pairs across the question pools, with 3 in Health Canada, 3 in FDA, 8 in EU MDR, and 8 in EU AI Act. Physical proximity does not establish that both excerpts are needed. Reviewers should confirm whether any pair warrants a jointly necessary evidence group.

## Reproduction details

The upload contained the expected Passage Relevance, Question Assessment, and Instructions sheets. Its core properties listed openpyxl as creator and supplied no title or description. These properties do not establish who reviewed the file. The upload SHA-256 was `a627abb5c3d2083745ba65c04ed633ac9b6871dd1715befd356285f5ec7a3c5e`. Both blank copies matched `4f4b06e5c445af7ee38ddaf86fad7a1ceb994658d20d13b0042587dbfab5afd5`.

Under the same exploratory caveat, BM25 retrieved research excerpts for Q014 (EU MDR clinical data sufficiency) without a direct top-five unit. It abstained on Q025 (FDA SBOM and threat modeling) and Q043 (EU AI Act user instructions and supervision), both labeled retrieve in the workbook. For Q043, two adjacent table rows were each marked direct. Check whether they cover separate parts of the question before treating them as independent units.

## Regression and integrity checks

The retrieval, adjudication, workbook, and Gate 1 tests passed (37 tests and 14 subtests). The selected Chat Buddy navigation and conversation tests and D2.6 import and source metadata tests passed (48 tests and 26 subtests). Frozen adjudication package verification, blank workbook verification, and Git whitespace checks passed. No tracked files changed. No live Gemini calls were made.
