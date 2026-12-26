import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from examples.dxf_polyline_receipt import inspect


@unittest.skipUnless(importlib.util.find_spec("ezdxf"), "optional ezdxf")
class DXFPolylineTests(unittest.TestCase):
    def test_native_same_vertices_different_arcs_and_closure(self):
        import ezdxf
        from ezdxf import bbox
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            expected = [(0, 0, 1), (10, 0, 0)]
            observations = [(1, False, "ARC", -5, 0, 0),
                            (0, False, "LINE", 0, 0, 1),
                            (-1, False, "ARC", 0, 5, 1),
                            (1, True, "ARC", -5, 0, 1)]
            for i, (bulge, closed, first, ymin, ymax, code) in enumerate(observations):
                with self.subTest(bulge=bulge, closed=closed):
                    doc = ezdxf.new("R2010", units=4)
                    poly = doc.modelspace().add_lwpolyline(
                        [(0, 0, bulge), (10, 0, 0)], format="xyb", close=closed)
                    path = root / f"{i}.dxf"
                    doc.saveas(path)
                    raw = path.read_bytes()
                    loaded = ezdxf.readfile(path).modelspace().query("LWPOLYLINE")[0]
                    self.assertEqual(loaded.get_points("xy"), [(0, 0), (10, 0)])
                    virtual = list(loaded.virtual_entities())
                    self.assertEqual(virtual[0].dxftype(), first)
                    self.assertEqual(len(virtual), 2 if closed else 1)
                    bounds = bbox.extents([loaded])
                    self.assertAlmostEqual(bounds.extmin.y, ymin)
                    self.assertAlmostEqual(bounds.extmax.y, ymax)
                    r = subprocess.run([sys.executable, str(Path(__file__).with_name("dxf_polyline_receipt.py")),
                                        str(path), "--handle", poly.dxf.handle, "--insunits", "4",
                                        "--closure", "open", "--coordinate-tolerance", "0",
                                        "--bulge-tolerance", "0", "--vertex", "0", "0", "1",
                                        "--vertex", "10", "0", "0"], capture_output=True, text=True)
                    self.assertEqual(r.returncode, code, r.stderr)
                    result = json.loads(r.stdout)
                    self.assertEqual(result["coordinate_errors"], [0, 0])
                    self.assertEqual(result["bulge_errors"], [abs(1-bulge), 0])
                    self.assertEqual(result["matches"], code == 0)
                    self.assertEqual(path.read_bytes(), raw)
            with self.assertRaises(ValueError):
                inspect(path, poly.dxf.handle, 6, expected, False, 0, 0)

    def test_selection_and_unsupported_width(self):
        import ezdxf
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "width.dxf"
            doc = ezdxf.new("R2010", units=4)
            poly = doc.modelspace().add_lwpolyline([(0, 0), (10, 0)])
            poly.dxf.const_width = 1
            doc.saveas(path)
            spec = [(0, 0, 0), (10, 0, 0)]
            with self.assertRaises(ValueError):
                inspect(path, poly.dxf.handle, 4, spec, False, 0, 0)
            with self.assertRaises(ValueError):
                inspect(path, "FFFF", 4, spec, False, 0, 0)
