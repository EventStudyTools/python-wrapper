"""Offline tests: configuration document construction and validation."""
import unittest

from eventstudytools.inputs import (
    ARCInput, AVCInput, AVyCInput, CATAInput, EDIInput,
)


class TestInputs(unittest.TestCase):
    def test_arc_defaults(self):
        doc = ARCInput().to_dict()
        self.assertEqual(doc["application"]["key"], "arc")
        keys = [ds["key"] for ds in doc["application"]["data_sources"]]
        self.assertEqual(keys, ["request_file", "firm_data", "market_data"])
        p = doc["parameters"]
        self.assertEqual(p["benchmark_model"], "mm")
        self.assertEqual(p["return_type"], "log")
        self.assertEqual(p["non_trading_days"], "later")
        self.assertEqual(p["result_file_type"], "csv")
        self.assertIn("aarptlz", p["test_statistics"])
        self.assertEqual(doc["task"], {"locale": "en"})

    def test_arc_rejects_bad_model(self):
        with self.assertRaises(ValueError):
            ARCInput(benchmark_model="nope")

    def test_arc_rejects_bad_statistic(self):
        with self.assertRaises(ValueError):
            ARCInput(test_statistics=["aart", "bogus"])

    def test_avc_model_vocabulary(self):
        self.assertEqual(AVCInput(benchmark_model="cmm").to_dict()
                         ["parameters"]["benchmark_model"], "cmm")
        with self.assertRaises(ValueError):
            AVCInput(benchmark_model="garch")

    def test_avyc_default_garch(self):
        doc = AVyCInput().to_dict()
        self.assertEqual(doc["application"]["key"], "avyc")
        self.assertEqual(doc["parameters"]["benchmark_model"], "garch")

    def test_cata_and_edi_files(self):
        self.assertEqual([ds["key"] for ds in CATAInput().to_dict()
                          ["application"]["data_sources"]],
                         ["text_data", "keywords_data"])
        self.assertEqual([ds["key"] for ds in EDIInput().to_dict()
                          ["application"]["data_sources"]],
                         ["text_data"])

    def test_email_in_task(self):
        doc = ARCInput(email="a@b.c").to_dict()
        self.assertEqual(doc["task"]["email"], "a@b.c")


if __name__ == "__main__":
    unittest.main()
