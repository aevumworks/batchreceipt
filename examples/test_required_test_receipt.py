import io
import unittest

from required_test_receipt import ReceiptResult, receipt


class RequiredReceiptTests(unittest.TestCase):
    def run_cases(self, *cases):
        return unittest.TextTestRunner(
            stream=io.StringIO(), resultclass=ReceiptResult
        ).run(unittest.TestSuite(cases))

    def test_pass_skip_missing_and_repeated(self):
        class Case(unittest.TestCase):
            def test_good(self):
                pass
            @unittest.skip("optional")
            def test_skip(self):
                pass
        good, skip = Case("test_good"), Case("test_skip")
        result = self.run_cases(good, skip)
        self.assertTrue(receipt(result, [good.id()])["matched"])
        report = receipt(result, [skip.id(), "absent.case"])
        self.assertTrue(report["suite_success"])
        self.assertFalse(report["matched"])
        self.assertEqual(report["required"], {skip.id(): "skipped", "absent.case": "missing"})
        duplicate = self.run_cases(Case("test_good"), Case("test_good"))
        self.assertEqual(receipt(duplicate, [good.id()])["required"][good.id()], "repeated")

    def test_expected_failure_is_not_pass(self):
        class Case(unittest.TestCase):
            @unittest.expectedFailure
            def test_bad(self):
                self.fail("expected")
        case = Case("test_bad")
        result = self.run_cases(case)
        self.assertTrue(result.wasSuccessful())
        self.assertEqual(receipt(result, [case.id()])["required"][case.id()], "not_passed")

    def test_unrelated_failure_is_not_ignored(self):
        class Case(unittest.TestCase):
            def test_good(self):
                pass
            def test_bad(self):
                self.fail("deliberate")
        good = Case("test_good")
        result = self.run_cases(good, Case("test_bad"))
        self.assertEqual(receipt(result, [good.id()])["required"][good.id()], "passed")
        self.assertFalse(receipt(result, [good.id()])["matched"])

    def test_skipped_subtest_is_not_full_success(self):
        class Case(unittest.TestCase):
            def test_partial(self):
                with self.subTest(part=1):
                    self.skipTest("optional")
                with self.subTest(part=2):
                    self.assertTrue(True)
        case = Case("test_partial")
        result = self.run_cases(case)
        self.assertTrue(result.wasSuccessful())
        self.assertFalse(receipt(result, [case.id()])["matched"])

    def test_required_list_is_explicit(self):
        result = self.run_cases()
        for required in ([], ["x", "x"], [" "]):
            with self.assertRaises(ValueError):
                receipt(result, required)


if __name__ == "__main__":
    unittest.main()
