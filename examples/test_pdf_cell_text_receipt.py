import unittest
from examples.pdf_cell_text_receipt import review

class CellTextReceipt(unittest.TestCase):
    def test_order_and_identifiers(self):
        a=[["0007","VALUE قيمة","12.34"]]
        self.assertTrue(review(a,a)["matched"])
        self.assertEqual(review(a,[["7","VALUE ةميق","12.34"]])["different_cells"],[[0,0],[0,1]])
        self.assertFalse(review(a,[["12.34","VALUE قيمة","0007"]])["matched"])
    def test_explicit_presentation_policy(self):
        a=[["VALUE قيمة","0007"]]
        self.assertFalse(review(a,[["VALUE ﻗﻴﻤﺔ","0007"]])["matched"])
        self.assertTrue(review(a,[["VALUE ﻗﻴﻤﺔ","0007"]],True)["matched"])
        self.assertFalse(review(a,[["VALUE ﺔﻤﻴﻗ","0007"]],True)["matched"])
        self.assertFalse(review(a,[["VALUE ﻗﻴﻤﺔ","０００７"]],True)["matched"])
    def test_shape_and_null(self):
        self.assertFalse(review([[""]],[[None]])["matched"])
        self.assertFalse(review([["x"]],[["x","y"]])["shape_matches"])
        with self.assertRaises(ValueError): review([["x"],[]],[["x"]])
