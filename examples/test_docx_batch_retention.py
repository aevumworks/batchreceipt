import importlib.util,unittest

@unittest.skipUnless(importlib.util.find_spec("docx"),"optional native python-docx required")
class BatchRetentionTests(unittest.TestCase):
    def test_isolated_collectors_preserve_xml_and_package_bounds(self):
        from examples.docx_batch_retention_replay import run
        rows={r["policy"]:r for r in run(total=8,paragraphs=100)["results"]}
        self.assertEqual(set(rows),{"default","every-4","every-1","disabled-control"})
        self.assertTrue(all(r["identical_document_xml"]==8 and r["live_after_final_gc"]==0 for r in rows.values()))
        self.assertLessEqual(rows["every-4"]["live_packages_peak"],3)
        self.assertEqual(rows["every-1"]["live_packages_peak"],0)
        self.assertEqual(rows["disabled-control"]["live_packages_peak"],8)
if __name__=="__main__":unittest.main()
