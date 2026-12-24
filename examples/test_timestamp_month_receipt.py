from datetime import datetime
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
import sys
from zoneinfo import ZoneInfo,ZoneInfoNotFoundError
from timestamp_month_receipt import parse_stamp,parse_month,load,audit

try:
    ZoneInfo("UTC");ZoneInfo("America/Los_Angeles");ZoneInfo("Asia/Shanghai")
    ZONES=True
except ZoneInfoNotFoundError:
    ZONES=False

class TimestampTests(unittest.TestCase):
    def test_explicit_offset_equivalent(self):
        self.assertEqual(parse_stamp("2024-02-01T00:00:00Z"),parse_stamp("2024-02-01T08:00:00+08:00"))
        self.assertEqual(parse_stamp("2024-02-29T23:59:59.999999+00:00").microsecond,999999)

    def test_reject_naive_impossible_or_unknown(self):
        for t in ("2024-02-01","2024-02-01T00:00:00","2024-02-30T00:00:00Z",
                  "2024-02-01T00:00:00-00:00","2024-02-01T00:00:00+00:60",
                  "2024-02-01T00:00:00.1234567Z","2024-02-01T24:00:00Z",
                  "2024-02-01T00:00:60Z"," 2024-02-01T00:00:00Z",""):
            with self.subTest(t=t),self.assertRaises(ValueError):
                parse_stamp(t)

    def test_month_validation(self):
        self.assertEqual(parse_month("2024-02"),(2024,2))
        for m in ("2024-2","2024-13","0000-01","2024-00"):
            with self.assertRaises(ValueError):
                parse_month(m)

    def test_csv_validation(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"data.csv"
            for raw in ("id,t\na,2024-01-01T00:00:00Z\na,2024-01-02T00:00:00Z\n",
                        "id,id,t\na,b,2024-01-01T00:00:00Z\n",
                        "id,t\n,2024-01-01T00:00:00Z\n",
                        "id,t\na,\n","id,t\na\n"):
                path.write_text(raw)
                with self.subTest(raw=raw),self.assertRaises(ValueError):
                    load(path,"id","t")


@unittest.skipUnless(ZONES,"IANA timezone data unavailable")
class MonthTests(unittest.TestCase):
    def rows(self,values):
        return {k:parse_stamp(v) for k,v in values.items()}

    def test_equal_counts_different_membership(self):
        rows=self.rows({"001":"2024-01-31T16:00:00Z","002":"2024-02-29T16:00:00Z",
                        "003":"2024-02-10T00:00:00Z"})
        r=audit(rows,"2024-02","UTC","Asia/Shanghai")
        self.assertEqual((r["first_count"],r["second_count"],r["count_delta"],r["changed_membership"]),(2,2,0,2))
        self.assertEqual([(x["key"],x["membership"]) for x in r["changes"]],[("001","second_only"),("002","first_only")])

    def test_dst_at_different_month_boundaries(self):
        rows=self.rows({"start":"2024-03-01T07:59:59Z","start2":"2024-03-01T08:00:00Z",
                        "end":"2024-04-01T06:59:59Z","end2":"2024-04-01T07:00:00Z"})
        r=audit(rows,"2024-03","UTC","America/Los_Angeles")
        self.assertEqual([(x["key"],x["membership"]) for x in r["changes"]],[("end","second_only"),("start","first_only")])
        self.assertTrue(r["changes"][0]["second_local"].endswith("-07:00"))
        self.assertTrue(r["changes"][1]["second_local"].endswith("-08:00"))

    def test_empty_and_naive_values_are_not_validated(self):
        for rows in ({}, {"x":datetime(2024,2,1)}):
            with self.assertRaises(ValueError):
                audit(rows,"2024-02","UTC","Asia/Shanghai")

    def test_same_zone_and_known_offset(self):
        rows=self.rows({"x":"2024-02-01T00:00:00+08:00"})
        r=audit(rows,"2024-02","Asia/Shanghai","Asia/Shanghai")
        self.assertEqual((r["first_count"],r["second_count"],r["changed_membership"]),(1,1,0))
        with self.assertRaises(ZoneInfoNotFoundError):
            audit(rows,"2024-02","UTC","Not/AZone")

    def test_cli_source_unchanged(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/"data.csv"
            f.write_text("id,t\n001,2024-01-31T16:00:00Z\n002,2024-02-29T16:00:00Z\n")
            before=hashlib.sha256(f.read_bytes()).digest()
            cmd=[sys.executable,str(Path(__file__).with_name("timestamp_month_receipt.py")),str(f),
                 "--key","id","--timestamp","t","--month","2024-02","--first-zone","UTC","--second-zone","Asia/Shanghai"]
            r=subprocess.run(cmd,capture_output=True,text=True)
            self.assertEqual(r.returncode,1)
            self.assertEqual(json.loads(r.stdout)["changed_membership"],2)
            self.assertEqual(hashlib.sha256(f.read_bytes()).digest(),before)
            same=subprocess.run(cmd[:-1]+["UTC"],capture_output=True,text=True)
            self.assertEqual(same.returncode,0)


if __name__=="__main__":
    unittest.main()

