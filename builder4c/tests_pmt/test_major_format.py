"""mutants.log con firmas C++: la localizacion conserva '::' (Clase::metodo,
std::string) y se lee igual que se escribe.

    python3 -m unittest discover -s tests_pmt -v
"""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pmt.major_format import MutantRecord, parse_mutant_line  # noqa: E402
from pmt.verify_dataset import mutant_lines  # noqa: E402


class MutantsLogRoundTrip(unittest.TestCase):
    def test_cpp_signature_keeps_double_colon(self):
        rec = MutantRecord(7, "ROR", "==", "<=", "src.catch2.catch_tostring",
                           "StringMaker<long>::convert(std::ostream&,unsigned char)",
                           42, "a == b", "a <= b")
        line = rec.to_log_line()
        self.assertIn("@StringMaker<long>::convert(std::ostream&,unsigned char):42:", line)
        back = parse_mutant_line(line)
        self.assertEqual(back, rec)

    def test_from_to_fields_never_contain_colons(self):
        rec = MutantRecord(3, "COR", "ns::ready(x)", "TRUE", "src.a", "A::f()",
                           5, "ns::ready(x)", "true")
        line = rec.to_log_line()
        self.assertTrue(line.startswith("3:COR:ns.ready(x):TRUE:src.a@A::f():5:"))
        back = parse_mutant_line(line)
        self.assertEqual((back.method, back.line, back.before), ("A::f()", 5, "ns::ready(x)"))

    def test_c_signature_and_java_style_unchanged(self):
        rec = MutantRecord(1, "LVR", "0", "POS", "src.hash_table",
                           "s_hash_for(struct hash_table_state*,const void*)",
                           10, "0", "1")
        self.assertEqual(parse_mutant_line(rec.to_log_line()), rec)
        java = "1:LVR:FALSE:TRUE:org.apache.commons.csv.CSVFormat:56:false |==> true"
        self.assertEqual(parse_mutant_line(java).method, None)

    def test_verify_dataset_reader_accepts_double_colon(self):
        rec = MutantRecord(9, "AOR", "+", "-", "src.x", "X::y(int)", 12,
                           "a + b", "a - b")
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "mutants.log").write_text(rec.to_log_line() + "\n",
                                                   encoding="utf-8")
            got = mutant_lines(Path(tmp))[9]
        self.assertEqual((got["class"], got["method"], got["line"], got["before"]),
                         ("src.x", "X::y(int)", 12, "a + b"))


if __name__ == "__main__":
    unittest.main()
