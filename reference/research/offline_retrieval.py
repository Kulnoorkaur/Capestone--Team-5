"""Deterministic, jurisdiction-scoped search over secondary research only."""

from collections import Counter
from copy import deepcopy
from math import log1p
import re

from reference.research.passages import FRAMEWORKS, SOURCE_ID, SOURCE_TOKEN


STOP = set("a an and are as at be by can could did do does for from had has have how i in is it its "
           "me my of on or our please should the their this to use was we what when where which who "
           "why will with would about describe explain find research summary software device".split())
ISSUE_PATTERNS = {
    "FDA": ("FDA-PCCP-LOCATOR", r"\b360e-[34]\b|\b515c\b"),
    "EU AI Act": ("UQ-1.4-03", r"\b2028\b|transition date|when .*appl"),
}
INTENTS = {"research_lookup", "legal_conclusion", "current_edition"}


def tokens(text):
    return [word for word in re.findall(r"[a-z0-9]+", text.casefold()) if word not in STOP]


def citation(passage):
    return {
        "passage_id": passage["passage_id"], "document_id": passage["document_id"],
        "document_sha256": passage["document_sha256"], "document_version": passage["document_version"],
        "location": passage["location"], "jurisdiction": passage["jurisdiction"],
        "quote": passage["text"], "authority_type": "team_authored_secondary_research",
    }


class OfflineRetriever:
    """Return secondary research excerpts or an explicit abstention, never legal answers."""

    def __init__(self, inventory, catalog):
        self.catalog = catalog
        self.passages = {p["passage_id"]: p for p in inventory["passages"]}
        if len(self.passages) != len(inventory["passages"]):
            raise ValueError("Duplicate passage IDs.")
        self.questions = inventory["manifest"]["unresolved_questions"]
        self.index = {}
        for framework in FRAMEWORKS:
            documents = [(pid, Counter(tokens(p["text"]))) for pid, p in self.passages.items()
                         if p["jurisdiction"] == framework]
            frequencies = Counter(term for _, terms in documents for term in terms)
            average = sum(sum(terms.values()) for _, terms in documents) / max(1, len(documents))
            self.index[framework] = documents, frequencies, average

    def rank(self, question, framework, top_k):
        documents, frequencies, average = self.index[framework]
        query = set(tokens(question))
        minimum = max(2, (len(query) + 2) // 3)
        scores = []
        for pid, terms in documents:
            shared = sorted(query & terms.keys())
            if len(shared) < minimum:
                continue
            length = sum(terms.values())
            scale = 1.2 * (0.25 + 0.75 * length / average)
            score = sum(log1p((len(documents) - frequencies[t] + 0.5) / (frequencies[t] + 0.5))
                        * terms[t] * 2.2 / (terms[t] + scale) for t in shared)
            scores.append((score, pid))
        return sorted(scores, key=lambda pair: (-pair[0], pair[1]))[:top_k]

    def search(self, question, *, framework, intent="research_lookup", top_k=5):
        if not isinstance(question, str) or intent not in INTENTS or type(top_k) is not int or top_k < 1:
            raise ValueError("Expected text, a supported intent, and a positive top_k.")
        result = {"framework": framework, "status": "abstained", "reason": None,
                  "qualified_review_required": True, "hits": [], "source_questions": []}
        if not isinstance(framework, str) or framework not in self.index:
            return {**result, "reason": "select_one_framework"}
        for sid in sorted(set(SOURCE_TOKEN.findall(question))):
            if not SOURCE_ID.fullmatch(sid) or sid not in self.catalog["sources"]:
                return {**result, "reason": "invalid_source_reference", "source_reference": sid}
            if self.catalog["sources"][sid]["metadata"]["Framework"] != framework:
                return {**result, "reason": "source_framework_mismatch", "source_reference": sid}
        issue = ISSUE_PATTERNS.get(framework)
        if issue and re.search(issue[1], question, re.I):
            result["source_questions"] = [{"id": issue[0], **self.questions[issue[0]]}]
            return {**result, "reason": "conflicting_citation" if framework == "FDA" else "unresolved_transition_date"}
        if intent == "current_edition":
            return {**result, "reason": "edition_not_verified"}
        if intent == "legal_conclusion":
            return {**result, "reason": "qualified_review_required"}

        ranked = self.rank(question, framework, top_k)
        if not ranked:
            return {**result, "reason": "insufficient_research_match"}
        question_ids = {ref for _, pid in ranked
                        for ref in self.passages[pid]["crosswalk"]["unresolved_question_references"]}
        result["source_questions"] = [
            {"id": key, **self.questions[key]} for key in sorted(question_ids & self.questions.keys())
        ]
        result["hits"] = [{
            "score": round(score, 8), "citation": citation(self.passages[pid]),
            "heading": self.passages[pid]["heading"],
            "review_status": self.passages[pid]["review_status"],
            "crosswalk": self.passages[pid]["crosswalk"],
        } for score, pid in ranked]
        result["status"] = "research_excerpts"
        return deepcopy(result)

    def unsupported_citations(self, result, *, ranked_ids):
        """Check quotation/provenance separately from semantic relevance."""
        invalid = []
        for hit in result["hits"]:
            cite = hit["citation"]
            pid = cite.get("passage_id")
            original = self.passages.get(pid)
            if (pid not in ranked_ids or original is None or original["jurisdiction"] != result["framework"]
                    or cite != citation(original)):
                invalid.append(pid)
        return invalid
