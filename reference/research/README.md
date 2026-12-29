# Offline regulatory research foundation

`manifest.v1.json` pins six team-authored DOCX artifacts by checksum. The four jurisdictional studies are eligible for offline experiments. D1.4 and D1.5 are comparison-only. The extractor opens only manifest-listed files and rejects duplicate IDs, duplicate hashes, mismatched checksums, and empty eligible documents. Original documents and production retrieval remain unchanged.

From the repository root:

```sh
PYTHONDONTWRITEBYTECODE=1 python -m reference.research.passages > /tmp/regulatory-research-inventory.json
PYTHONDONTWRITEBYTECODE=1 python -m unittest reference.research.test_passages -q
```

The JSON contains original paragraph or table-row text, document review metadata, physical DOCX block/row locations, and heading context. A passage ID combines the document identifier, a checksum prefix, and the physical location. The full hash is also recorded. IDs are stable for unchanged DOCX bytes. New editions get new passage IDs. Locations are document locators, never legal pinpoints. The extractor reads the document body and paragraph hyperlinks. It does not OCR diagrams or resolve every numbered footnote and bibliography shorthand.

A crosswalk separates literal identifier and recorded URL matches from candidate topic mappings. URL matching uses the same scheme, host, path, query, and fragment after basic formatting normalization. It does not dereference URLs or verify claim support. Candidates use small jurisdiction-scoped topic patterns. Candidate D2.6 nodes derive from matching requirement membership in the existing literal trees. Neither an exact recorded reference nor a candidate mapping verifies source status, authority, currency, or legal applicability.

Unresolved references and issue IDs remain visible, including the FDA PCCP locator discrepancy and the EU AI Act transition-date question. Source editions are reproduced from the existing catalog with their unverified status. No mapping is marked reviewer-approved. The inventory can support offline retrieval and citation tests after review of the candidate links. It is not connected to Chat Buddy, D2.6, or the production RAG loader.
