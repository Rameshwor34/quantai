import copy
import json
import unittest
from pathlib import Path

from scripts.compare_option_reproducibility import compare, differences, independent_economics, verify_report

ROOT=Path(__file__).resolve().parents[1]


class OptionReproducibilityCases(unittest.TestCase):
    def test_actual_synthetic_reports_differ_only_in_tiny_iv_fields(self):
        local=json.loads((ROOT/"reports/option_chain_local_reproducibility_witness.json").read_text())
        hosted=json.loads((ROOT/"reports/installed_finance_option_hosted_detail.json").read_text())
        fixture=json.loads((ROOT/"scripts/fixtures/option_chain_scenario.json").read_text())
        result=compare(local,hosted,fixture)
        self.assertFalse(result["exact_native_bytes_match"])
        self.assertEqual(len(result["differences"]),10)
        self.assertLess(result["max_absolute_difference"],1e-15)
        self.assertLess(result["local_economics"]["max_iv_price_reproduction_error"],1e-15)
        self.assertLess(result["hosted_economics"]["max_iv_price_reproduction_error"],1e-15)
        self.assertEqual(result["local_economics"]["sum_absolute_midpoint_adjustments"],
                         result["hosted_economics"]["sum_absolute_midpoint_adjustments"])
        changed=copy.deepcopy(local)
        changed["synthetic_report"]["fitted_points"][0]["normalized_feasible_call"]+=0.01
        with self.assertRaises(ValueError):
            verify_report(changed)
        with self.assertRaises(ValueError):
            differences(local["synthetic_report"],changed["synthetic_report"])
        with self.assertRaises(ValueError):
            independent_economics(changed["synthetic_report"],fixture)

    def test_nontrivial_numeric_or_structural_change_fails_closed(self):
        a={"fitted_points":[{"annual_implied_volatility":0.2,"normalized_feasible_call":0.1}]}
        b=copy.deepcopy(a)
        b["fitted_points"][0]["annual_implied_volatility"]+=1e-9
        with self.assertRaises(ValueError):
            differences(a,b)
        b=copy.deepcopy(a)
        b["fitted_points"][0]["normalized_feasible_call"]+=1e-16
        with self.assertRaises(ValueError):
            differences(a,b)
        with self.assertRaises(ValueError):
            differences(a,{"fitted_points":[]})
