import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from reconcile import Entry, InputError, parse_cents, read_entries, reconcile
ROOT = Path(__file__).resolve().parents[1]

class MoneyTests(unittest.TestCase):
    def test_exact(self):
        for text, expected in [("0.10",10), ("1.2",120), ("12",1200), ("-0.01",-1),
                               ("+13.75",1375), ("-0.00",0), ("999999999999999.99",99999999999999999)]:
            with self.subTest(text=text):
                self.assertEqual(parse_cents(text), expected)

    def test_reject_nonfixed(self):
        for text in ("1.001", "1e2", "NaN", "Infinity", "", ".1", "1.", "1,000", "١.١", "1000000000000000"):
            with self.subTest(text=text), self.assertRaises(InputError):
                parse_cents(text)

class ReconcileTests(unittest.TestCase):
    def test_all_statuses(self):
        a = read_entries(ROOT / "examples/left.csv")
        b = read_entries(ROOT / "examples/right.csv")
        result = reconcile(a,b,True)
        self.assertEqual(result["reference_groups"],6)
        self.assertEqual(result["exception_groups"],5)
        self.assertEqual(result["status_counts"],{k:1 for k in result["status_counts"]})
        self.assertEqual([x["reference"] for x in result["groups"]], [f"SYN-{i:03}" for i in range(1,7)])

    def test_zero_and_negative(self):
        rows = [Entry("zero","USD",0),Entry("credit","USD",-125)]
        self.assertEqual(reconcile(rows,rows)["matched_groups"],2)

    def test_duplicate_detected_even_missing_other_side(self):
        row=Entry("x","USD",1)
        self.assertEqual(reconcile([row,row],[])["status_counts"]["duplicate_reference"],1)

    def test_reordering_invariant(self):
        a = read_entries(ROOT / "examples/left.csv")
        b = read_entries(ROOT / "examples/right.csv")
        self.assertEqual(reconcile(a,b,True),reconcile(a[::-1],b[::-1],True))

    def test_privacy(self):
        result=reconcile([Entry("PRIVATE_SENTINEL","USD",1)],[])
        self.assertNotIn("PRIVATE_SENTINEL",json.dumps(result))
        self.assertFalse(result["contains_raw_references"])

    def test_empty(self):
        self.assertEqual(reconcile([],[])["reference_groups"],0)

    def test_input_shape_errors(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"data.csv"
            for data in ("", "reference,currency,reference\na,USD,a\n",
                         "reference,currency,amount\na,USD\n",
                         "reference,currency,amount\na,USD,1,extra\n",
                         "reference,currency,amount\na,usd,1\n",
                         'reference,currency,amount\n"unclosed,USD,1\n'):
                with self.subTest(data=data):
                    p.write_text(data,encoding="utf-8")
                    with self.assertRaises(InputError):
                        read_entries(p)

    def test_header_reorder_and_bom(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"data.csv"
            p.write_text("currency,amount,reference\nUSD,0.10,x\n",encoding="utf-8-sig")
            self.assertEqual(read_entries(p),[Entry("x","USD",10)])

class CLITests(unittest.TestCase):
    def run_cli(self,*args):
        return subprocess.run([sys.executable,str(ROOT/"reconcile.py"),*map(str,args)],capture_output=True,text=True)

    def test_demo(self):
        r=self.run_cli(ROOT/"examples/left.csv",ROOT/"examples/right.csv")
        self.assertEqual(r.returncode,0,r.stderr)
        self.assertEqual(json.loads(r.stdout)["matched_groups"],1)
        self.assertNotIn("SYN-001",r.stdout)

    def test_strict_and_details(self):
        r=self.run_cli(ROOT/"examples/left.csv",ROOT/"examples/right.csv","--strict","--details")
        self.assertEqual(r.returncode,1)
        self.assertIn("SYN-001",r.stdout)

    def test_perfect_in_strict_mode(self):
        p=ROOT/"examples/right.csv"
        r=self.run_cli(p,p,"--strict")
        self.assertEqual(r.returncode,0)
        self.assertEqual(json.loads(r.stdout)["exception_groups"],0)

    def test_invalid_does_not_emit_data(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"PRIVATE_FILENAME.csv"
            p.write_text("reference,currency,amount\nPRIVATE_SENTINEL,USD,private-amount\n")
            r=self.run_cli(p,ROOT/"examples/right.csv")
            self.assertEqual(r.returncode,2)
            self.assertEqual(r.stdout,"")
            self.assertNotIn("PRIVATE",r.stderr)

if __name__=="__main__":
    unittest.main()
