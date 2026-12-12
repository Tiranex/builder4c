import sys
import tempfile
import unittest
from pathlib import Path

from pmt.coverage_gcov import collect_coverage_json


def _cmd(code):
    return f'"{sys.executable}" -c "import sys; sys.exit({code})"'


class CollectCoverageWarningsTest(unittest.TestCase):
    """Un test que termina mal durante la cobertura no escribe .gcda: hay que avisar."""

    def test_aviso_si_el_test_falla(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "obj").mkdir()
            with self.assertLogs("pmt.coverage_gcov", level="WARNING") as cm:
                cov = collect_coverage_json(root, ["src/a.c"], "obj",
                                            lambda t: _cmd(134), ["t1"], timeout_s=30)
            self.assertEqual(cov, {"t1": {"src/a.c": set()}})
            self.assertTrue(any("codigo 134" in m and "t1" in m for m in cm.output))

    def test_sin_aviso_si_el_test_pasa(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "obj").mkdir()
            with self.assertNoLogs("pmt.coverage_gcov", level="WARNING"):
                collect_coverage_json(root, ["src/a.c"], "obj",
                                      lambda t: _cmd(0), ["t1"], timeout_s=30)


if __name__ == "__main__":
    unittest.main()
