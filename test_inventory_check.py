import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = json.loads((HERE / "source.json").read_text())
CLAIMS = json.loads((HERE / "claims.json").read_text())


class InventoryCheck(unittest.TestCase):
    def setUp(self):
        self.source = copy.deepcopy(SOURCE)
        self.claims = copy.deepcopy(CLAIMS)

    def run_cli(self, source_text=None, claims_text=None):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp) / "source.json", Path(tmp) / "claims.json"
            a.write_text(json.dumps(self.source) if source_text is None else source_text)
            b.write_text(json.dumps(self.claims) if claims_text is None else claims_text)
            return subprocess.run([sys.executable, str(HERE / "inventory_check.py"), str(a), str(b)],
                                  capture_output=True, text=True, cwd=tmp, timeout=4)

    def check_report(self, code):
        result = self.run_cli()
        self.assertEqual(result.returncode, code, result.stderr)
        self.assertEqual(result.stderr, "")
        return json.loads(result.stdout)

    def repair(self):
        for row in self.claims[:2]:
            row["count"] = self.source[0]["buckets"][row["bucket"]]
            row["source"]["column"] = row["bucket"]

    def check_invalid(self, source_text=None, claims_text=None):
        result = self.run_cli(source_text, claims_text)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("Invalid input", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_exact_demo(self):
        result = self.run_cli()
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, (HERE / "demo-output.json").read_text())
        data = json.loads(result.stdout)
        self.assertTrue(data["totals_equal"])
        self.assertEqual((data["matched"], data["review"]), (2, 2))

    def test_correct_full_claims_pass(self):
        self.repair()
        report = self.check_report(0)
        self.assertEqual(report["matched"], 4)

    def test_wrong_column_when_values_equal(self):
        self.repair()
        self.claims[2]["source"]["column"] = "reserved"
        report = self.check_report(1)
        self.assertEqual(report["cells"][2]["reasons"], ["column_bucket_mismatch"])

    def test_wrong_item_when_values_equal(self):
        self.repair()
        self.source[0]["buckets"]["available"] = 5
        self.claims[0]["count"] = 5
        self.claims[0]["source"]["row"] = "R8"
        report = self.check_report(1)
        self.assertEqual(report["cells"][0]["reasons"], ["row_item_mismatch"])

    def test_missing_claim_not_silently_ignored(self):
        self.repair()
        self.claims.pop()
        report = self.check_report(1)
        self.assertEqual(report["cells"][3]["reasons"], ["missing_claim"])

    def test_unknown_row_does_not_pass(self):
        self.repair()
        self.claims[0]["source"]["row"] = "R9"
        report = self.check_report(1)
        self.assertEqual(report["cells"][0]["reasons"], ["unknown_source_cell"])

    def test_wrong_unit_does_not_pass(self):
        self.repair()
        self.claims[0]["unit"] = "packs"
        report = self.check_report(1)
        self.assertEqual(report["cells"][0]["reasons"], ["unit_mismatch"])

    def test_bad_count_not_treated_as_missing(self):
        self.repair()
        self.claims[0]["count"] = 8
        report = self.check_report(1)
        self.assertEqual(report["cells"][0]["reasons"], ["cited_cell_value_mismatch", "expected_cell_value_mismatch"])

    def test_extra_item_is_reported(self):
        self.repair()
        row = copy.deepcopy(self.claims[0])
        row["item"] = "Other-kit"
        self.claims.append(row)
        report = self.check_report(1)
        self.assertIn("unexpected_item", report["cells"][-1]["reasons"])

    def test_duplicate_source_row_rejected(self):
        self.source[1]["row"] = self.source[0]["row"]
        self.check_invalid()

    def test_duplicate_claim_rejected(self):
        self.claims.append(self.claims[0])
        self.check_invalid()

    def test_boolean_values_rejected(self):
        self.source[0]["buckets"]["available"] = True
        self.check_invalid()

    def test_malformed_duplicate_json_fields_rejected(self):
        self.check_invalid(claims_text='[{"item":"a","item":"b"}]')

    def test_no_source_rows_rejected(self):
        self.source.clear()
        self.check_invalid()

    def test_empty_claims_need_review(self):
        self.claims.clear()
        report = self.check_report(1)
        self.assertEqual(report["review"], 4)

    def test_input_order_does_not_change_output(self):
        self.source.reverse()
        self.claims.reverse()
        report = self.check_report(1)
        self.assertEqual(report, json.loads((HERE / "demo-output.json").read_text()))
