import itertools
import unittest

from capitalbridge.analysis import CASES, parse_inputs, valuation, valuation_bridge
from capitalbridge.web import app


class ValuationBridgeTests(unittest.TestCase):
    def setUp(self):
        self.case = CASES["hd"]
        self.base = parse_inputs({})[2]

    def test_identity_and_single_driver(self):
        self.assertEqual(valuation_bridge(self.case, self.base)["change"], 0)
        bridge = valuation_bridge(self.case, {**self.base, "tax": 30})
        self.assertAlmostEqual(bridge["contributions"]["tax"], bridge["change"])

    def test_all_orders_against_subset_weights(self):
        target = dict(self.base, growth=-3, terminal=1, wacc=11, tax=30, working_capital=8)
        bridge = valuation_bridge(self.case, target)
        drivers = tuple(bridge["contributions"])
        self.assertEqual(bridge["evaluations"], 32)
        totals = dict.fromkeys(drivers, 0.0)
        orders = list(itertools.permutations(drivers))
        for order in orders:
            inputs = self.base.copy()
            previous = bridge["base_value"]
            for key in order:
                inputs[key] = target[key]
                current = valuation(self.case, inputs)["enterprise_value"]
                totals[key] += current - previous
                previous = current
        for key in drivers:
            self.assertAlmostEqual(totals[key] / len(orders), bridge["contributions"][key])
        self.assertAlmostEqual(bridge["residual"], 0)

    def test_infeasible_intermediate_and_exports(self):
        with app.test_client() as client:
            for path in ["/", "/report.html", "/report.json"]:
                reply = client.get(path, query_string={"wacc": 1.5, "terminal": 1})
                self.assertEqual(reply.status_code, 200)
                self.assertIn(b'intermediate combination', reply.data)
                valid = client.get(path, query_string={"preset": "downside"})
                self.assertIn(b'contributions' if path.endswith('json') else b'Contribution (USD m)', valid.data)
