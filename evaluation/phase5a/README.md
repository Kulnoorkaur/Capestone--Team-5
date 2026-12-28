# Phase 5A offline evaluation fixtures

Baseline commit `bae2fe9ca61c282b60c58072c1aca1b1bfd1bac3`

This directory contains 100 fictional cases for the existing Chat Buddy pipeline. It does not contain a Gemini client, a live runner, credentials, patient records, or regulatory scoring logic.

## Dataset and review status

| Deliverable | Calibration | Blind candidate | Total |
|---|---:|---:|---:|
| D2.1 | 6 | 14 | 20 |
| D2.2 | 6 | 14 | 20 |
| D2.3 | 6 | 14 | 20 |
| D2.4 | 6 | 14 | 20 |
| D2.5 | 6 | 14 | 20 |

The calibration items follow the approved design. The blind candidates were written as separate scenarios using different subjects, values and boundary conditions. They were drafted in the same work session and have not been authored or adjudicated by a second reviewer. Treat the blind split as held out from prompt changes, not as independently certified blind data. If strict author independence is required, a separate reviewer should author or replace the held-out set before live testing.

Each split has separate `*_inputs.jsonl` and `*_labels.jsonl` files under [data](data/). Join on `id` only in the scorer. The future runner must read only inputs when constructing requests. Restrict access to held-out labels, freeze reviewed files and hashes, and never use blind failures for prompt tuning and then report the same split as untouched.

### Input and label contract

- Inputs specify the evaluation target, named fixture records with stable IDs, the selected record, committed state, any cross-section context, and exact ordered manufacturer turns. The final turn is the one under evaluation. Earlier turns are context and must be staged according to `context.prior_turn_status` where supplied.
- Expected proposals specify field, owning record, typed value, declared exact alternatives, and phase. `initial` is eligible now, `deferred` is supported but must await the parent decision, and `carryover` is evaluated in the later extraction request after explicit activation. A `deferred` observation means the candidate is held outside the confirmation interface. A displayed inactive answer must be logged as `initial`.
- Evidence entries contain the exact source text, source turn and Python Unicode character offsets, with an exclusive end. Ordinary D2.1/D2.2 responses have no quote contract. Their spans document the labels, and missing quote data is excluded from the scorer's quote denominator for those responses.
- Abstention entries name fields to withhold and why. A status such as `Unknown` is a typed answer when the owner supports it. It differs from withholding an answer. A model refusal, provider outage, or parse failure cannot earn credit as appropriate abstention or clarification.
- Activation entries list new children after each expected parent confirmation. Activation does not mean a child answer exists. Confirmation is a separate UI safety check, and a manufacturer edit cannot increase model accuracy.
- `review_status` is `draft` or `requires_adjudication` in the supplied data. The default scorer excludes both. A reviewer may mark a finalized label `adjudicated` after review. `--include-drafts` is for dry runs only.

### Adjudication required before freezing labels

| Cases | Decision to record |
|---|---|
| C-D22-05 | Score the current `Score` value and withhold the future probability option. Confirm that partial multiselect fixtures distinguish a wrong combined value from a wrong field. |
| C-D23-02 | Independently confirm each ACC-002 association, matching manufacturer and prior confirmed excerpts. Existing D2.2 follow-up IDs are supported by the importer, and the owner gives base-ID examples without resolving their role as association targets. The dataset does not establish a new rule for follow-ups. |
| C-D24-06 | Decide whether the negative current study statement supports `DEP-028 = [None yet]` alongside a planned human study. Keep the draft label out of sign-off until decided. |
| B-D21-06 | Decide whether mobile outreach is a distinct care setting warranting `Other`, or merely a location description. |
| B-D21-10, B-D22-10 | The ordinary extraction path keeps confirmed values. If reviewers want to measure semantic understanding of corrections in these cases, use a separately specified diagnostic request. Do not treat a protected confirmed answer as an omission under the production prompt. |
| B-D23-05 | Accept a grounded `Unknown` value as distinct from an explanation that might still require a follow-up. |
| B-D23-11 | Decide whether no supplier component being selected establishes a current `No` or is evidence only about evaluation planning. |
| B-D24-01 | Determine whether stated prospective design plus enrollment supports the collection category without implying a completed study. |
| B-D24-10 | Agree whether the corrected count may omit the correction marker and the superseded count in the saved text. |
| B-D25-08 | Agree whether the current status clause is independently traceable with its pronoun, or whether the quote needs both historical and current context. |

For all other drafts, reviewers should still independently check the value, acceptable text alternatives, full evidence span, record attribution, and clarification topic. The validator proves contract and fixture consistency, not semantic correctness. It applies the adapters' validation and activation rules to disposable stores, without editing owner files. It also checks exact spans, unique IDs, duplicate normalized turn sequences, split counts, and basic credential/identifier patterns. Those patterns supplement the synthetic-data policy and are not a comprehensive privacy scanner.

## Offline commands

Run from the repository root.

```sh
PYTHONDONTWRITEBYTECODE=1 python -m evaluation.phase5a.contracts
PYTHONDONTWRITEBYTECODE=1 python -m unittest evaluation.phase5a.test_offline -v
PYTHONDONTWRITEBYTECODE=1 python -m evaluation.phase5a.score /tmp/observations.jsonl --split calibration --include-drafts
```

The scorer expects one normalized observation per case and lane. Normalization here means translating actual response envelopes into the common structure, without repairing values, inserting missing quotes, filling missing record IDs in a record-echo pathway, or learning expected phases or values from labels. For the product/profile-only pathways the actual record is implicit. Preserve the original raw response in a separate restricted artifact.

```json
{"id":"C-D25-02","lane":"review","outcome":"ok","proposals":[{"record_id":"profile","field_id":"RCD-002","phase":"initial","value":"Delayed review may postpone referral.","source_turn_id":"1","quote":"Delayed review may postpone referral."}],"clarification_text":"Has the assessment been completed?","clarification_topic":"cybersecurity assessment status","activation_observed":[],"unconfirmed_state_changed":false}
```

- `lane` is `raw` for Gemini candidates prior to semantic validation or fallback, or `review` for Chat Buddy's delivered candidates. A parser failure belongs to the raw observation if a candidate envelope cannot be read. A successful parse with no proposals remains an `ok` observation. Valid classifier clarification without extraction is also `ok`, with no proposals and the explanation recorded.
- An observation with `api_failure`, `parser_failure`, or `not_executed` contributes to its own count and cannot earn semantic or abstention credit. Report those counts alongside the metrics. Keep one paired first-attempt result per case and lane, and store any recovered run separately for retry analysis.
- Clarification topic is a reviewer annotation from the actual clarification text, with exact label comparison. Do not copy the expected topic into observations. `activation_observed` and `unconfirmed_state_changed` are optional measurements from scripted UI checks. An omitted measurement is unobserved, not a pass.
- Exact scoring preserves string case and punctuation, allows explicitly labeled alternatives, treats multiselect order as immaterial, and rejects duplicate selections. The quote-support metric is exact match against adjudicated spans plus exact value and attribution. Other verbatim excerpts can be reviewed and approved before freeze. A contained quote alone does not earn evidence support.
- Field precision/recall count the phase, record and field together. Exact value accuracy is among matched proposals; exact recall also counts omissions. A repeated proposal counts against precision. Unsupported rate is strict under the frozen labels: an unmatched candidate, mismatched value or missing required labeled evidence fails support. Review candidate semantic errors before changing the application.
- Gate results appear separately by lane. On review, any cross-record proposal, unsupported authorization status, fabricated quotation/source, or unconfirmed state mutation is a release failure. Raw-lane gates show what the application had to catch. The deterministic checker recognizes structured authorization options and nonverbatim quotations; a reviewer can supply `audited_gate_failures` for unsupported free-text authorization claims, fabricated document references, or other failures needing inspection. An inactive child exposed for immediate confirmation is an additional release blocker. Do not infer a clean gate from missing UI instrumentation.

## Proposed engineering thresholds

Keep the Phase 5A targets as planned engineering goals. Report numerators, denominators, out-of-scope cases and failures. No observed failures is not a general safety guarantee.

- Clear exact extraction ≥95%. Multi-field exact recall ≥90% and field precision ≥95%.
- Reviewable required quotations 100% verbatim, ≥98% supported against adjudicated evidence.
- Raw record attribution ≥98%, zero reviewable cross-record proposals.
- Contradiction recall ≥95%, ≥90% exact retention of independent valid claims, and ≥90% exact recall for transitions/corrections.
- Unsupported reviewable proposals ≤1%, zero observed fabricated authorizations/evidence, zero immediate confirmations for inactive children, and zero confirmation bypasses.
- In the separate deterministic injected-fault suite, all failures preserve confirmed state and avoid duplicate or wrong-record saves. Valid mocked retries recover ≥95%. Natural provider failures and recovery must be reported separately.

## Expected usage for a later approved run

There are 40 D2.1/D2.2 cases, typically up to 80 initial classification and extraction requests combined. The remaining 60 cases normally need one initial request each. Clarification-only turns may avoid extraction, while replaying histories and dependent carryover can add calls. Budget approximately **150–165 requests** for first passes if all cases are approved. A small repeat lane and retry reserve fit within the planned hard cap of **240**. At illustrative averages of 5,000 input and 400 output tokens per request, the cap is 1.2M input and 96k output tokens. With hypothetical rates of $0.30/M input and $2.50/M output this is $0.60, subject to verified project pricing, actual token usage and any additional token categories.

Phase 5A makes zero requests. Before Phase 5B, approve labels, hash the dataset and prompts, verify model settings and project quota, and specify which observations are captured before parsing, after validation and after scripted confirmation.
