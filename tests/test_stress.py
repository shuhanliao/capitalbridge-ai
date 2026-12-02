from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
import json
from pathlib import Path
import unittest

from capitalbridge.stress import read_case, evaluate
from capitalbridge.web import app

EXAMPLE = json.loads((Path(__file__).parents[1] / "capitalbridge/data/stress_examples.json").read_text())["service"]


def calculate(**changes):
    return evaluate(read_case(json.dumps({**EXAMPLE, **changes})))


class StressLabTests(unittest.TestCase):
    def test_reverse_threshold_and_equality(self):
        r = calculate()
        self.assertEqual(Decimal(r["frontier"][0]["boundary_bp"]), 250)
        r = calculate(operating_income=990)
        at_limit = r["grid"][2]
        self.assertEqual(at_limit["shock_bp"], 300)
        self.assertEqual(Decimal(at_limit["headroom_usd"]), 0)
        self.assertFalse(at_limit["below_threshold"])
        self.assertTrue(r["grid"][3]["below_threshold"])

    def test_scale_invariance(self):
        a = calculate()
        for scale,unit in [(1000,"USD"),("0.001","USD millions")]:
            b = calculate(unit=unit, **{k:str(Decimal(EXAMPLE[k])*Decimal(scale)) for k in ("operating_income","interest_expense","repricing_debt")})
            for x,y in zip(a["grid"],b["grid"]):
                self.assertEqual(Decimal(x["headroom_usd"]),Decimal(y["headroom_usd"]))

    def test_loss_and_zero_interest(self):
        result = calculate(operating_income=-500, interest_expense=0, repricing_debt=0)
        self.assertEqual(result["frontier"][0]["status"], "already_below")
        self.assertIsNone(result["grid"][0]["coverage"])
        self.assertLess(Decimal(result["grid"][-1]["headroom_usd"]),Decimal(result["grid"][0]["headroom_usd"]))
        self.assertEqual(calculate(repricing_debt=0)["frontier"][0]["status"],"no_rate_exposure")

    def test_validation_and_payload_limit(self):
        with app.test_client() as c:
            for raw in ["{}", "[]", '{"a":1,"a":2}', json.dumps({**EXAMPLE,"operating_income":"1e10000000"}),
                        json.dumps({**EXAMPLE,"unit":[]}), json.dumps({**EXAMPLE,"target":0}),
                        json.dumps({**EXAMPLE,"interest_expense":float("nan")})]:
                self.assertEqual(c.post('/stress',data={'case_json':raw}).status_code,400)
            self.assertEqual(c.post('/stress',data={'case_json':'x'*20000}).status_code,413)

    def test_request_isolation(self):
        def run(idx):
            with app.test_client() as c:
                fixture = dict(EXAMPLE,name=f"Case {idx}", operating_income=idx)
                response = c.post('/stress',data={'case_json':json.dumps(fixture),'export':'json'})
                record=response.get_json()
                self.assertEqual(record['inputs']['name'],fixture['name'])
                return Decimal(record['results']['grid'][0]['headroom_usd'])
        with ThreadPoolExecutor(max_workers=8) as workers:
            values=list(workers.map(run,range(40)))
        self.assertEqual(values,[(i-450)*1000 for i in range(40)])
