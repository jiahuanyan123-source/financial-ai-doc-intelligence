from __future__ import annotations

import unittest
from pathlib import Path

from finai_docintelligence.analyzer import analyze, compute_metrics, detect_risks, extract_fields
from finai_docintelligence.model import SourceLine


ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "examples" / "sample_issuer_credit_note.md"


class AnalyzerTests(unittest.TestCase):
    def test_mixed_scales_preserve_original_facts_and_risk_direction(self) -> None:
        rows = ["Cash: 500 mn", "Short-term debt: 1 bn", "Total debt: 4 billion",
                "EBITDA: 500 million", "Interest expense: 0.25 bn", "Revenue: 2000 m",
                "Operating cash flow: 300 mn", "Capital expenditure: 1 bn"]
        lines = [SourceLine(i, row) for i, row in enumerate(rows, 1)]
        fields = extract_fields(lines)
        metrics = compute_metrics(fields)
        self.assertEqual((fields["cash"].value, fields["cash"].unit), (500, "mn"))
        self.assertEqual(metrics["cash_to_short_term_debt"].value, 0.5)
        self.assertEqual(metrics["debt_to_ebitda"].value, 8)
        self.assertEqual(metrics["interest_coverage"].value, 2)
        self.assertEqual(metrics["debt_to_revenue"].value, 2)
        self.assertAlmostEqual(metrics["free_cash_flow"].value, -0.7)
        self.assertEqual(metrics["free_cash_flow"].unit, "bn")
        self.assertIn("Liquidity", {r.category for r in detect_risks(fields, metrics, lines)})

    def test_matching_scales_keep_the_cash_flow_unit(self) -> None:
        for suffix, expected in [(" mn", "mn"), ("", "unit")]:
            lines = [SourceLine(1, "Operating cash flow: 5" + suffix), SourceLine(2, "Capital expenditure: 7" + suffix)]
            fields = extract_fields(lines)
            metrics = compute_metrics(fields)
            self.assertEqual(metrics["free_cash_flow"].unit, expected)
            self.assertIn(f"-2.00 {expected}", detect_risks(fields, metrics, lines)[0].message)

    def test_ambiguous_units_are_not_silently_combined(self) -> None:
        fields = extract_fields([SourceLine(1, "Cash: 20"), SourceLine(2, "Short-term debt: 1 bn")])
        with self.assertRaisesRegex(ValueError, "specify units"):
            compute_metrics(fields)

    def test_zero_denominator_omits_ratio(self) -> None:
        fields = extract_fields([SourceLine(1, "Cash: 20 mn"), SourceLine(2, "Short-term debt: 0 bn")])
        self.assertNotIn("cash_to_short_term_debt", compute_metrics(fields))

    def test_extracts_core_fields(self) -> None:
        result = analyze(SAMPLE)

        self.assertEqual(result.fields["issuer"].value, "North River Infrastructure Group")
        self.assertEqual(result.fields["rating"].value, "AAA")
        self.assertEqual(result.fields["industry"].value, "Transportation Infrastructure")
        self.assertEqual(result.fields["total_debt"].value, 78.0)

    def test_computes_credit_metrics(self) -> None:
        result = analyze(SAMPLE)

        self.assertAlmostEqual(result.metrics["debt_to_ebitda"].value, 78.0 / 8.2, places=4)
        self.assertAlmostEqual(result.metrics["cash_to_short_term_debt"].value, 12.0 / 18.5, places=4)
        self.assertAlmostEqual(result.metrics["interest_coverage"].value, 8.2 / 2.4, places=4)
        self.assertAlmostEqual(result.metrics["free_cash_flow"].value, 5.1 - 9.8, places=4)

    def test_detects_risk_flags(self) -> None:
        result = analyze(SAMPLE)
        categories = {risk.category for risk in result.risks}

        self.assertIn("Leverage", categories)
        self.assertIn("Liquidity", categories)
        self.assertIn("Cash flow", categories)
        self.assertIn("Capital structure", categories)
        self.assertIn("Contingent liability", categories)
        self.assertNotIn("Legal risk", categories)

    def test_generates_analyst_questions(self) -> None:
        result = analyze(SAMPLE)

        self.assertTrue(any("short-term debt" in question for question in result.analyst_questions))
        self.assertTrue(any("capex" in question for question in result.analyst_questions))


if __name__ == "__main__":
    unittest.main()
