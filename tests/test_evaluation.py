from __future__ import annotations

import json
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Sequence

from finai_docintelligence.embedding_retrieval import (
    EmbeddingRetrieverUnavailable,
    embed_texts_with_hashing,
)
from finai_docintelligence.evaluation import evaluate_case, evaluate_cases, load_cases, render_eval_markdown
from finai_docintelligence.retrieval import retrieve_lines


ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "examples" / "sample_issuer_credit_note.md"
CASES = ROOT / "examples" / "rag_eval_cases.json"
MULTI_DOC_CASES = ROOT / "examples" / "multi_doc_rag_eval_cases.json"


class RetrievalEvalTests(unittest.TestCase):
    def test_scoped_retrieval_does_not_use_answer_labels(self) -> None:
        cases = load_cases(ROOT / "examples" / "zh_eval_cases.json")
        case = cases[1]
        result = evaluate_case(case, top_k=2, retriever="issuer-scoped")
        self.assertTrue(result.passed)
        wrong = replace(case, source_label=cases[0].source_label, source_path=cases[0].source_path,
                        forbidden_sources=(), expected_lines=(1,), expected_terms=("other",))
        changed = evaluate_case(wrong, top_k=2, retriever="issuer-scoped")
        self.assertFalse(changed.passed)
        self.assertEqual(result.retrieved_lines, changed.retrieved_lines)
        self.assertEqual(evaluate_case(cases[-1], retriever="issuer-scoped").retrieved_lines, ())

    def test_scoped_retrieval_falls_back_for_multiple_or_absent_names(self) -> None:
        case = load_cases(ROOT / "examples" / "zh_eval_cases.json")[0]
        for query in ("甲公司和乙公司现金余额", "现金余额"):
            question = replace(case, question=query)
            self.assertEqual(evaluate_case(question, retriever="issuer-scoped").retrieved_lines,
                             evaluate_case(question).retrieved_lines)
        with self.assertRaisesRegex(ValueError, "issuer metadata"):
            evaluate_case(replace(case, issuers=case.issuers[:1]), retriever="issuer-scoped")

    def test_chinese_fixture_keeps_unanswerable_questions_in_pass_rate(self) -> None:
        report = evaluate_cases(ROOT / "examples" / "zh_eval_cases.json", top_k=2)
        self.assertEqual(len(report.cases), 6)
        self.assertEqual(report.top_k, 2)
        unanswered = [case for case in report.cases if not case.expected_lines]
        self.assertEqual(len(unanswered), 2)
        self.assertTrue(all(c.passed == (not c.retrieved_lines) for c in unanswered))
        self.assertEqual(report.pass_rate, sum(c.passed for c in report.cases) / 6)
        self.assertIn("No-answer cases: 2", render_eval_markdown(report))

    def test_peer_terms_cannot_complete_the_target_citation(self) -> None:
        case = replace(load_cases(MULTI_DOC_CASES)[0], question="North River cash debt wastewater",
                       expected_terms=("wastewater",), forbidden_sources=())
        result = evaluate_case(case, top_k=20)
        self.assertTrue(any("wastewater" in line.text.lower() for line in result.retrieved_lines))
        self.assertEqual(result.line_recall, 1.0)
        self.assertEqual(result.term_coverage, 0.0)
        self.assertFalse(result.passed)

    def test_nonpositive_limits_cannot_force_abstention(self) -> None:
        case = replace(load_cases(CASES)[0], expected_lines=(), expected_terms=())
        for k in (0, -1):
            for mode in ("source-prior", "embedding"):
                with self.assertRaisesRegex(ValueError, "top_k"):
                    evaluate_case(case, top_k=k, retriever=mode)

    def test_single_document_cannot_bypass_the_declared_corpus(self) -> None:
        with TemporaryDirectory() as temp:
            path = Path(temp) / "bad.json"
            payload = json.loads(CASES.read_text(encoding="utf-8"))
            payload["documents"] = [{"path": "different.md"}]
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "absent"):
                evaluate_cases(path)

    def test_chinese_query_retrieves_matching_evidence(self) -> None:
        with TemporaryDirectory() as temp:
            path = Path(temp) / "sample.md"
            path.write_text("\u5e74\u5ea6\u8bf4\u660e\n\u73b0\u91d1\u4f59\u989d\u4e3a 100\n\u4e0b\u4e00\u8282\n", encoding="utf-8")
            query = "\u73b0\u91d1\u4f59\u989d"
            result = retrieve_lines(str(path), query, top_k=1)
            self.assertEqual([line.line_number for line in result], [2])

    def test_no_answer_case_accepts_empty_evidence(self) -> None:
        case = load_cases(CASES)[0]
        result = evaluate_case(replace(case, question="unmatchableword", expected_lines=(), expected_terms=()))
        self.assertTrue(result.passed)
        self.assertIsNone(result.line_recall)

    def test_no_answer_case_rejects_retrieved_evidence(self) -> None:
        case = load_cases(CASES)[0]
        result = evaluate_case(replace(case, expected_lines=(), expected_terms=()))
        self.assertFalse(result.passed)
        self.assertTrue(result.retrieved_lines)

    def test_mixed_answerability_preserves_answerable_recall(self) -> None:
        with TemporaryDirectory() as temp:
            path = Path(temp) / "mixed.json"
            path.write_text(json.dumps({"cases": [
                {"id": "answer", "source": str(SAMPLE), "question": "short-term debt and cash position", "expected_lines": [23], "expected_terms": ["cash"]},
                {"id": "abstain", "source": str(SAMPLE), "question": "unmatchableword", "expected_lines": [], "expected_terms": []},
            ]}), encoding="utf-8")
            report = evaluate_cases(path)
        self.assertEqual(report.average_line_recall, 1.0)
        self.assertEqual(report.pass_rate, 1.0)
        self.assertIn("Line recall@k: n/a", render_eval_markdown(report))

    def test_retrieves_expected_liquidity_lines(self) -> None:
        results = retrieve_lines(str(SAMPLE), "short-term debt and cash position", top_k=3)
        line_numbers = {item.line_number for item in results}

        self.assertIn(23, line_numbers)
        self.assertIn(24, line_numbers)

    def test_retrieval_result_carries_source_label(self) -> None:
        results = retrieve_lines(
            str(SAMPLE),
            "short-term debt and cash position",
            top_k=1,
            source_label="sample_issuer_credit_note.md",
        )

        self.assertEqual(results[0].source, "sample_issuer_credit_note.md")

    def test_rag_eval_baseline_passes_sample_cases(self) -> None:
        report = evaluate_cases(CASES, top_k=5)

        self.assertEqual(len(report.cases), 4)
        self.assertGreaterEqual(report.average_line_recall, 1.0)
        self.assertGreaterEqual(report.average_term_coverage, 0.8)
        self.assertEqual(report.average_source_hit, 1.0)
        self.assertEqual(report.average_distractor_leak_rate, 0.0)
        self.assertEqual(report.pass_rate, 1.0)

    def test_multi_doc_eval_reports_source_and_distractor_metrics(self) -> None:
        report = evaluate_cases(MULTI_DOC_CASES, top_k=5)

        self.assertEqual(len(report.cases), 4)
        self.assertEqual(report.average_source_hit, 1.0)
        self.assertLessEqual(report.average_distractor_leak_rate, 0.05)
        self.assertGreaterEqual(report.pass_rate, 0.5)
        self.assertTrue(all(item.retrieved_lines for item in report.cases))

    def test_embedding_retriever_requires_explicit_backend(self) -> None:
        with self.assertRaises(EmbeddingRetrieverUnavailable):
            evaluate_cases(MULTI_DOC_CASES, top_k=5, retriever="embedding")

    def test_embedding_retriever_can_be_selected_with_injected_backend(self) -> None:
        def embed_texts(texts: Sequence[str]) -> list[list[float]]:
            vectors: list[list[float]] = []
            for text in texts:
                lowered = text.lower()
                vectors.append(
                    [
                        1.0 if "north river" in lowered else 0.0,
                        1.0 if "short-term debt" in lowered else 0.0,
                        1.0 if "cash" in lowered else 0.0,
                        1.0 if "external guarantees" in lowered else 0.0,
                        1.0 if "east bay" in lowered else 0.0,
                        1.0 if "harbor city" in lowered else 0.0,
                        1.0 if "government grants" in lowered else 0.0,
                    ]
                )
            return vectors

        result = evaluate_case(load_cases(MULTI_DOC_CASES)[0], top_k=5, retriever="embedding", embed_texts=embed_texts)
        retrieved_target_lines = {item.line_number for item in result.retrieved_lines if item.source == result.source}

        self.assertEqual(result.source_hit, 1.0)
        self.assertIn(23, retrieved_target_lines)
        self.assertIn(24, retrieved_target_lines)

    def test_hashing_embedding_backend_is_deterministic(self) -> None:
        first = embed_texts_with_hashing(["North River cash position"], dimensions=128)
        second = embed_texts_with_hashing(["North River cash position"], dimensions=128)

        self.assertEqual(first, second)
        self.assertEqual(len(first[0]), 128)

    def test_hashing_embedding_eval_passes_toy_multi_doc_fixture(self) -> None:
        report = evaluate_cases(
            MULTI_DOC_CASES,
            top_k=5,
            retriever="embedding",
            embed_texts=lambda texts: embed_texts_with_hashing(texts, dimensions=128),
        )

        self.assertEqual(report.average_line_recall, 1.0)
        self.assertEqual(report.average_term_coverage, 1.0)
        self.assertEqual(report.average_source_hit, 1.0)
        self.assertEqual(report.average_distractor_leak_rate, 0.0)
        self.assertEqual(report.pass_rate, 1.0)
        self.assertEqual(report.retriever, "embedding")


if __name__ == "__main__":
    unittest.main()
