"""Offline field-aware lexical candidate. The Phase 6D baseline is unchanged."""

from collections import Counter
from math import log1p
import re
import unicodedata

from reference.research.offline_retrieval import OfflineRetriever, tokens


# General regulatory vocabulary, shared by corpus and queries. No fixture IDs.
ALIASES = {
    "CDS": "clinical decision support",
    "SaMD": "software as a medical device",
    "MLMD": "machine learning enabled medical device",
    "PCCP": "predetermined change control plan",
    "SBOM": "software bill of materials",
    "QMS": "quality management system",
    "PMS": "post market surveillance",
    "PMA": "premarket approval",
    "IFU": "instructions for use",
    "UDI": "unique device identification",
    "SRN": "single registration number",
    "MDL": "medical device licence",
}
CANONICAL = {
    "licensing": "licence", "license": "licence", "licences": "licence", "licenses": "licence",
    "criteria": "criterion", "predicates": "predicate", "classes": "class",
    "independently": "independent", "representativeness": "representative",
    "predefined": "prespecified", "endpoints": "endpoint",
}
QUERY_FILLER = set("fictional hypothetical report reports discussed discusses say study query overview "
                   "look lookup looking topic source sources describe says".split())
ABBREVIATIONS = re.compile(r"\b(?:" + "|".join(ALIASES) + r")\b", re.I)
EXPANSIONS = {term.casefold(): phrase for term, phrase in ALIASES.items()}


def normalized_tokens(text):
    text = unicodedata.normalize("NFKC", text).casefold()
    text = re.sub(r"pre[\s‐‑–-]+(specified|market)", r"pre\1", text)
    text = re.sub(r"postmarket", "post market", text)
    text = re.sub(r"\b510\s*\(\s*k\s*\)", "510k", text)
    text = ABBREVIATIONS.sub(lambda match: EXPANSIONS[match[0]], text)
    return [CANONICAL.get(term, term) for term in tokens(text) if term not in QUERY_FILLER]


class FieldAwareRetriever(OfflineRetriever):
    """Body-ranked results with a small heading contribution."""

    def __init__(self, inventory, catalog):
        super().__init__(inventory, catalog)
        self.fields = {}
        for fw, (documents, _, _) in self.index.items():
            rows = []
            frequencies = Counter()
            for pid, _ in documents:
                passage = self.passages[pid]
                body = Counter(normalized_tokens(passage["text"]))
                heading = Counter(normalized_tokens(passage["heading"]))
                rows.append((pid, body, heading))
                frequencies.update(body.keys() | heading.keys())
            average = sum(sum(body.values()) for _, body, _ in rows) / max(1, len(rows))
            self.fields[fw] = rows, frequencies, average

    def rank(self, question, framework, top_k):
        rows, frequencies, average = self.fields[framework]
        query = set(normalized_tokens(question))
        # Constrain heading-only matches. The larger field is still the body.
        minimum = max(2, (len(query) + 4) // 5)
        scores = []
        for pid, body, heading in rows:
            shared = query & (body.keys() | heading.keys())
            if len(shared) < minimum or len(query & body.keys()) < 2:
                continue
            scale = 1.2 * (0.40 + 0.60 * sum(body.values()) / average)
            score = 0.0
            for term in sorted(shared):
                weight = body[term] + 0.30 * min(heading[term], 1)
                idf = log1p((len(rows) - frequencies[term] + 0.5) / (frequencies[term] + 0.5))
                score += idf * weight * 2.2 / (weight + scale)
            scores.append((score, pid))
        return sorted(scores, key=lambda pair: (-pair[0], pair[1]))[:top_k]
