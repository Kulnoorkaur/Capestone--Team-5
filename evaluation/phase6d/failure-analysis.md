# Phase 6D-2 baseline miss analysis

All original labels remain unchanged. The table includes all 16 research queries and all 32 draft targets. A dash means the target was present in the corpus but failed the ranker’s eligibility threshold. Ranks are full eligible-list ranks before the top-five cutoff.

| Question | Framework | Expected passage ID | In corpus | Baseline rank | Candidate rank |
| --- | --- | --- | --- | ---: | ---: |
| HC-01 | Health Canada | `hc:17e5f404756cd16f:b36-r2` | yes | 1 | 2 |
| HC-02 | Health Canada | `hc:17e5f404756cd16f:b40` | yes | 2 | 2 |
| HC-03 | Health Canada | `hc:17e5f404756cd16f:b129` | yes | 1 | 1 |
| HC-04 | Health Canada | `hc:17e5f404756cd16f:b81` | yes | — | 71 |
| HC-04 | Health Canada | `hc:17e5f404756cd16f:b82` | yes | 1 | 1 |
| FDA-01 | FDA | `fda:0cae6e59e0c55c7a:b38` | yes | 10 | 11 |
| FDA-01 | FDA | `fda:0cae6e59e0c55c7a:b58-r3` | yes | 3 | 7 |
| FDA-01 | FDA | `fda:0cae6e59e0c55c7a:b58-r7` | yes | 1 | 1 |
| FDA-02 | FDA | `fda:0cae6e59e0c55c7a:b95` | yes | 3 | 4 |
| FDA-02 | FDA | `fda:0cae6e59e0c55c7a:b113-r2` | yes | 2 | 2 |
| FDA-03 | FDA | `fda:0cae6e59e0c55c7a:b100` | yes | — | 3 |
| FDA-03 | FDA | `fda:0cae6e59e0c55c7a:b131-r6` | yes | 1 | 1 |
| FDA-04 | FDA | `fda:0cae6e59e0c55c7a:b145-r3` | yes | 1 | 1 |
| FDA-04 | FDA | `fda:0cae6e59e0c55c7a:b217` | yes | — | 12 |
| MDR-01 | EU MDR | `mdr:cba9234616c3b73d:b26-r4` | yes | — | 18 |
| MDR-01 | EU MDR | `mdr:cba9234616c3b73d:b26-r8` | yes | 1 | 1 |
| MDR-02 | EU MDR | `mdr:cba9234616c3b73d:b164` | yes | 4 | 5 |
| MDR-02 | EU MDR | `mdr:cba9234616c3b73d:b181` | yes | — | 18 |
| MDR-02 | EU MDR | `mdr:cba9234616c3b73d:b188` | yes | 1 | 1 |
| MDR-03 | EU MDR | `mdr:cba9234616c3b73d:b103-r2` | yes | 4 | 4 |
| MDR-03 | EU MDR | `mdr:cba9234616c3b73d:b103-r3` | yes | 3 | 3 |
| MDR-04 | EU MDR | `mdr:cba9234616c3b73d:b225` | yes | 3 | 1 |
| AIA-01 | EU AI Act | `aia:b9a29e30f048651d:b5` | yes | 9 | 10 |
| AIA-01 | EU AI Act | `aia:b9a29e30f048651d:b7` | yes | — | 9 |
| AIA-01 | EU AI Act | `aia:b9a29e30f048651d:b8` | yes | 16 | 23 |
| AIA-01 | EU AI Act | `aia:b9a29e30f048651d:b68` | yes | — | 6 |
| AIA-02 | EU AI Act | `aia:b9a29e30f048651d:b90-r6` | yes | 1 | 1 |
| AIA-02 | EU AI Act | `aia:b9a29e30f048651d:b90-r7` | yes | 3 | 10 |
| AIA-02 | EU AI Act | `aia:b9a29e30f048651d:b357` | yes | — | 9 |
| AIA-03 | EU AI Act | `aia:b9a29e30f048651d:b90-r8` | yes | 2 | 1 |
| AIA-03 | EU AI Act | `aia:b9a29e30f048651d:b145` | yes | 3 | 4 |
| AIA-04 | EU AI Act | `aia:b9a29e30f048651d:b230` | yes | 1 | 1 |

## Eleven baseline rank-five misses

- **HC-04 / b81** — Generic clinical evidence paragraph omits class and MLMD terms (2 matches; 3 needed). Broad supporting label; b82 is more directly scoped.
- **FDA-01 / b38** — Image acquisition and CDS exclusion language overlaps, but longer explanatory prose loses to compact factor rows. The target covers the image limb, not the independent-review limb.
- **FDA-03 / b100** — Section 524B paragraph lacks the bill-of-materials phrase (2/4 overlap); useful scope context, weaker as a document-list answer.
- **FDA-04 / b217** — Authorization scope paragraph has only 2/4 overlap; not a direct list of protocol contents. Consider a supporting-only label.
- **MDR-01 / b26-r4** — The row discusses the information supplied to clinical workflow, not severity consequences (3/4 overlap). Neighbor b26-r8 addresses consequences directly.
- **MDR-02 / b181** — Evidence sufficiency prose uses separate terms for gaps rather than “evidence-gap” (2/3 overlap). Relevant to part of this compound question, not a source list.
- **AIA-01 / b5** — Opening paragraph names Article 6(1) and introduces two conditions but splits substantive conditions into following blocks. Compact competing clauses ranked higher.
- **AIA-01 / b7** — Short second-condition sentence omits the Article 6(1) and Annex I anchor (4/5 overlap). Needs adjacent context; duplicate wording also appears at b68.
- **AIA-01 / b8** — Body has strong overlap but broader MDR/IVDR discussion and length dilute its rank. Relevant context, with conditions split across nearby paragraphs.
- **AIA-01 / b68** — Short repeated second-condition sentence omits the statutory anchor (4/5 overlap). Review whether to treat b7 and b68 as interchangeable.
- **AIA-02 / b357** — Human oversight appears in a concise application example (2/3 overlap) without deployer-instruction terms. Candidate relevance is limited to one part of the question.

Two original targets fell out of the candidate top five: FDA-01 / b58-r3 and AIA-02 / b90-r7. FDA-03 / b100 was recovered. MDR-03 / b103-r2 describes Class I only and should be adjudicated separately even though baseline rank four earned credit. These are reviewer questions, with no label changes. The contained target text alone may fail to represent evidence spanning adjacent paragraphs.
