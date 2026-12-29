"""Verify the consolidated research directory without model or network access."""

import importlib.util
from pathlib import Path
from types import ModuleType
import unittest
from unittest.mock import Mock, patch

from app.rag.document_retriever import add_source_metadata, chunk_document, load_word_document


ROOT = Path(__file__).resolve().parents[1]
RESEARCH = ROOT / "data" / "regulatory_documents"
JURISDICTION_DOCUMENTS = {
    "Canada": "Health Canada Regulatory Process.docx",
    "USA": "1.2 FDA Regulatory Process for AI-Enabled Medical Device Software.docx",
    "EU MDR": "European Union Medical Device Regulatory Process for Medical Device Software (MDSW).docx",
    "EU AI Act": "European Union Artificial Intelligence Act Regulatory Process for AI-Enabled Medical Device Software.docx",
}


class RegulatoryDocumentDiscoveryTests(unittest.TestCase):
    def test_all_four_jurisdictional_documents_are_discoverable_and_readable(self):
        discovered = {path.name: path for path in RESEARCH.glob("*.docx")}
        for jurisdiction, name in JURISDICTION_DOCUMENTS.items():
            with self.subTest(jurisdiction=jurisdiction):
                self.assertIn(name, discovered)
                text = load_word_document(discovered[name])
                self.assertGreater(len(text.strip()), 1000)
                self.assertIn(name.removesuffix(".docx").removeprefix("1.2 "), text)

    def test_active_corpus_remains_canada_and_fda_only(self):
        semantic = ModuleType("app.rag.semantic_retriever")
        semantic.retrieve_semantic_chunks = Mock(side_effect=AssertionError("Unexpected semantic lookup"))
        llm = ModuleType("app.llm.llm_client")
        llm.ask_llm = Mock(side_effect=AssertionError("Unexpected Gemini call"))
        spec = importlib.util.spec_from_file_location(
            "regulatory_discovery_test_pipeline", ROOT / "app" / "rag" / "rag_pipeline.py"
        )
        pipeline = importlib.util.module_from_spec(spec)
        with patch.dict("sys.modules", {semantic.__name__: semantic, llm.__name__: llm}):
            spec.loader.exec_module(pipeline)

        expected = []
        paths = []
        for jurisdiction in ("Canada", "USA"):
            name = JURISDICTION_DOCUMENTS[jurisdiction]
            paths.append(str(Path("data") / "regulatory_documents" / name))
            expected.extend(add_source_metadata(chunk_document(load_word_document(RESEARCH / name)), name,
                                                jurisdiction))
        with patch.object(pipeline, "load_word_document", side_effect=lambda path: load_word_document(ROOT / path)) as load:
            self.assertEqual(pipeline.load_regulatory_evidence(), expected)
        self.assertEqual([call.args[0] for call in load.call_args_list], paths)
        semantic.retrieve_semantic_chunks.assert_not_called()
        llm.ask_llm.assert_not_called()


if __name__ == "__main__":
    unittest.main()
