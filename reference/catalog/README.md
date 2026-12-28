# Phase 6B-2A draft-aware source catalog

`load_source_catalog(workbook_path)` defaults to the D1.6 workbook and reuses the offline audit's read-only workbook loader. It returns JSON-compatible maps keyed by requirement, source, and unresolved-question ID. Each record includes its original workbook metadata and row location. Excel dates and times are rendered as ISO strings. The workbook remains the source of truth.

`resolve_requirement(catalog, requirement_id)` attaches the relevant source register and issue records. Malformed IDs raise `ValueError`, and well-formed unknown IDs raise `KeyError`. A missing source, invalid link, or framework mismatch remains visible in that link's status. A resolved link identifies a matching workbook record. Its status does not attest to authoritative text, current edition, legal applicability, or completion of an open issue.

The pinpoint and effective-date fields belong to the requirement row. The workbook does not pair individual clauses or effective dates with individual sources on a multi-source row. Source records retain the register's type text alongside a category for explicitly labeled binding, guidance, draft guidance, and standards. Mixed and other types retain their original text. The catalog reports missing or unresolved editions and URLs and treats recorded entries as unverified. A requirement's draft status remains visible regardless of source link resolution.

The catalog is independent of D2.6 and includes evidence-only requirements. It performs no URL requests, regulatory interpretations, or assessment decisions. It does not contain a second copy of the workbook.

Run the offline tests from the repository root:

```sh
PYTHONDONTWRITEBYTECODE=1 python -m unittest reference.catalog.test_source_catalog -q
```
