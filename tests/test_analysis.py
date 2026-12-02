import math
import unittest

from capitalbridge.analysis import CASES, analyze, get_debt, parse_inputs


class AnalysisTests(unittest.TestCase):
    def setUp(self):
        self.base = parse_inputs({})[2]
        self.hd = CASES["hd"]
        self.low = CASES["low"]

    def test_statement_amounts_and_ratios(self):
        data = analyze(self.hd, self.base)
        self.assertEqual(get_debt(self.hd), 55772)
        self.assertAlmostEqual(data["metrics"]["current_ratio"], 34391 / 32424)
        self.assertAlmostEqual(data["metrics"]["quick_ratio"], 6986 / 32424)
        self.assertAlmostEqual(data["metrics"]["sales_growth"], 100 * 5169 / 159514)
        self.assertAlmostEqual(data["metrics"]["interest_coverage"], 20890 / 2412)
        self.assertTrue(next(r for r in data["credit"]["rules"] if r["name"] == "Cash flow trend")["flag"])

    def test_negative_book_equity_has_no_debt_to_equity_result(self):
        data = analyze(self.low, self.base)
        self.assertEqual(get_debt(self.low), 39921)
        self.assertIsNone(data["metrics"]["debt_equity"])
        self.assertAlmostEqual(data["metrics"]["debt_assets"], 100 * 39921 / 54144)
        self.assertTrue(next(r for r in data["credit"]["rules"] if r["name"] == "Book equity")["flag"])

    def test_closed_form_cash_flow_valuation_with_zero_sales_growth(self):
        assumptions = {**self.base, "growth": 0, "terminal": 0}
        value = analyze(self.hd, assumptions)["valuation"]
        cash = 20890 * 0.75 + 4121 - 3679
        self.assertAlmostEqual(value["enterprise_value"], cash / 0.09, places=8)
        self.assertAlmostEqual(value["equity_value"], cash / 0.09 - 54383, places=8)

    def test_sensitivity_center_and_monotonicity(self):
        value = analyze(self.hd, self.base)["valuation"]
        grid = value["sensitivity"]
        self.assertEqual(grid[2][2], value["enterprise_value"])
        self.assertGreater(grid[0][2], grid[-1][2])
        self.assertLess(grid[2][0], grid[2][-1])

    def test_invalid_sensitivity_cells_are_explicit(self):
        inputs = {**self.base, "wacc": 2.5, "terminal": 2}
        matrix = analyze(self.hd, inputs)["valuation"]["sensitivity"]
        self.assertIsNone(matrix[0][-1])
        self.assertTrue(math.isfinite(matrix[2][2]))

    def test_debt_repricing_and_zero_shock(self):
        result = analyze(self.hd, self.base)["credit"]
        self.assertAlmostEqual(result["extra_interest"], 139.43)
        self.assertAlmostEqual(result["stressed_coverage"], 20890 / (2412 + 139.43))
        zero = analyze(self.hd, {**self.base, "shock": 0})["credit"]
        self.assertAlmostEqual(zero["stressed_coverage"], 20890 / 2412)

    def test_multiple_bridge_and_identified_source(self):
        profile = analyze(self.low, self.base, "Reviewer worksheet")
        self.assertEqual(profile["valuation"]["multiple_values"][1]["enterprise"], 148164)
        self.assertEqual(profile["valuation"]["multiple_values"][1]["equity"], 109225)
        self.assertEqual(profile["multiple_source"], "Reviewer worksheet")

    def test_input_validation(self):
        for item in ({"wacc": "nan"}, {"exposure": "101"}, {"growth": "abc"},
                     {"shock": "-1"}, {"wacc": "2", "terminal": "2"}, {"preset": "made-up"}):
            with self.subTest(item=item):
                self.assertTrue(parse_inputs(item)[-1])
