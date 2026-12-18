import unittest

from ratio_plan import build_plan, unique_mapping


class RatioPlanTests(unittest.TestCase):
    def setUp(self):
        self.mapping = dict(vanilline="VAN", phb="PHB", acide_vanillique="AV",
                            acide_phb="APHB", J32="R32", J33="R33", J34="R34",
                            J35="R35", J36="R36")

    def test_exact_workbook_formulas(self):
        plan = build_plan(self.mapping)
        self.assertEqual([row["formula"] for row in plan], [
            "[VAN] / [PHB]", "[AV] / [PHB]", "[APHB] / [PHB]",
            "[VAN] / [AV]", "[VAN] / [APHB]"])
        self.assertEqual([row["cell"] for row in plan],
                         ["J32", "J33", "J34", "J35", "J36"])
        self.assertEqual([row["keyword"] for row in plan],
                         ["R32", "R33", "R34", "R35", "R36"])

    def test_custom_native_keywords(self):
        self.mapping["vanilline"] = "VAN_2026"
        self.assertEqual(build_plan(self.mapping)[0]["numerator"], "VAN_2026")

    def test_missing_key(self):
        del self.mapping["phb"]
        with self.assertRaises(ValueError):
            build_plan(self.mapping)

    def test_unknown_key(self):
        self.mapping["extra"] = "EXTRA"
        with self.assertRaises(ValueError):
            build_plan(self.mapping)

    def test_duplicate_keyword(self):
        self.mapping["J32"] = "van"
        with self.assertRaises(ValueError):
            build_plan(self.mapping)

    def test_invalid_keywords(self):
        for value in ("", "1PHB", "PHB\n", "PHB] + [VAN", "PH B", None, 1):
            self.mapping["phb"] = value
            with self.assertRaises(ValueError):
                build_plan(self.mapping)

    def test_duplicate_json_key(self):
        with self.assertRaises(ValueError):
            unique_mapping([("phb", "PHB"), ("phb", "OTHER")])

    def test_mapping_not_mutated(self):
        before = dict(self.mapping)
        build_plan(self.mapping)
        self.assertEqual(before, self.mapping)


if __name__ == "__main__":
    unittest.main()
