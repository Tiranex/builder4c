"""Comprobaciones de pmt.verify_dataset sobre tests y filas repetidos en el raw.

    python3 -m unittest discover -s tests_pmt -v
"""

import io
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pmt import build_dataset  # noqa: E402
from pmt.verify_dataset import Report, verify_static  # noqa: E402

SRC = """\
int add(int a, int b) {
    return a + b;
}
"""

NEW_CHECKS = ("test_repetido_en_testMap", "fila_repetida_en_covMap",
              "fila_repetida_en_killMap")


class RepeatedRawEntries(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.repo = root / "repo"
        (self.repo / "src").mkdir(parents=True)
        (self.repo / "src" / "calc.c").write_text(SRC, encoding="utf-8")
        self.pdir = root / "Demo_1"
        self.raw = self.pdir / "raw"
        self.raw.mkdir(parents=True)
        self.write_raw(
            tests=["1,ctest.demo[t_add]", "2,ctest.demo[t_other]"],
            cov=["1,1", "2,1"],
            kill=["1,1,FAIL"])
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            rc = build_dataset.main(["--input", str(self.raw), "--project", "Demo",
                                     "--version", "1", "--language", "cpp",
                                     "--src-root", str(self.repo),
                                     "--keep-missing-source", "--out", str(self.pdir)])
        self.assertEqual(rc, 0)

    def tearDown(self):
        self.tmp.cleanup()

    def write_raw(self, tests, cov, kill):
        (self.raw / "mutants.log").write_text(
            "1:AOR:+:-:src.calc@add(int,int):2:return a + b; |==> return a - b;\n",
            encoding="utf-8")
        (self.raw / "testMap.csv").write_text(
            "TestNo,TestName\n" + "\n".join(tests) + "\n", encoding="utf-8")
        (self.raw / "covMap.csv").write_text(
            "TestNo,MutantNo\n" + "\n".join(cov) + "\n", encoding="utf-8")
        (self.raw / "killMap.csv").write_text(
            "TestNo,MutantNo,[FAIL | TIME | EXC]\n" + "\n".join(kill) + "\n",
            encoding="utf-8")
        (self.raw / "kill.csv").write_text(
            "MutantNo,[FAIL | TIME | EXC | LIVE]\n1,FAIL\n", encoding="utf-8")

    def verify(self):
        rep = Report("Demo_1")
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            verify_static(self.pdir, self.repo, None, rep)
        return rep

    def test_clean_raw_has_no_repeated_entries(self):
        rep = self.verify()
        for kind in NEW_CHECKS:
            self.assertNotIn(kind, rep.errors)
        # el dataset minimo es coherente con su raw
        self.assertNotIn("KillingTests_distinto_de_killMap", rep.errors)
        self.assertNotIn("PassingTests_distinto_de_covMap", rep.errors)

    def test_repeated_test_and_rows_are_errors(self):
        # el mismo test dos veces (como dos TEST_F de igual nombre en un
        # binario gtest) con sus filas de covMap/killMap duplicadas
        self.write_raw(
            tests=["1,ctest.demo[t_add]", "2,ctest.demo[t_other]", "3,ctest.demo[t_add]"],
            cov=["1,1", "1,1", "2,1"],
            kill=["1,1,FAIL", "1,1,FAIL"])
        rep = self.verify()
        self.assertEqual(rep.errors["test_repetido_en_testMap"], 1)
        self.assertEqual(rep.errors["fila_repetida_en_covMap"], 1)
        self.assertEqual(rep.errors["fila_repetida_en_killMap"], 1)
        self.assertEqual(rep.examples["fila_repetida_en_covMap"], ["test 1 mutante 1"])
        # un mismo test con veredictos distintos tambien es una fila repetida
        self.write_raw(tests=["1,ctest.demo[t_add]", "2,ctest.demo[t_other]"],
                       cov=["1,1", "2,1"], kill=["1,1,FAIL", "1,1,EXC"])
        rep = self.verify()
        self.assertEqual(rep.errors["fila_repetida_en_killMap"], 1)
        self.assertNotIn("test_repetido_en_testMap", rep.errors)


class ConstOverloads(unittest.TestCase):
    """`f()` y `f() const` son dos funciones; dos `f()` no const, un error."""

    def ventanas(self, first, second):
        src = (f"int Box::get(){first} {{\n    return a + 1;\n}}\n"
               f"int Box::get(){second} {{\n    return a + 2;\n}}\n")
        with tempfile.TemporaryDirectory() as tmp:
            repo, pdir = Path(tmp) / "repo", Path(tmp) / "Demo_1"
            raw = pdir / "raw"
            (repo / "src").mkdir(parents=True)
            raw.mkdir(parents=True)
            (repo / "src" / "box.cpp").write_text(src, encoding="utf-8")
            for name, text in {
                "mutants.log":
                    "1:AOR:+:-:src.box@Box::get():2:return a + 1; |==> return a - 1;\n"
                    "2:AOR:+:-:src.box@Box::get():5:return a + 2; |==> return a - 2;\n",
                "testMap.csv": "TestNo,TestName\n1,ctest.demo[t]\n",
                "covMap.csv": "TestNo,MutantNo\n1,1\n1,2\n",
                "killMap.csv": "TestNo,MutantNo,[FAIL | TIME | EXC]\n1,1,FAIL\n",
                "kill.csv": "MutantNo,[FAIL | TIME | EXC | LIVE]\n1,FAIL\n2,LIVE\n",
            }.items():
                (raw / name).write_text(text, encoding="utf-8")
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                self.assertEqual(build_dataset.main([
                    "--input", str(raw), "--project", "Demo", "--version", "1",
                    "--language", "cpp", "--src-root", str(repo),
                    "--keep-missing-source", "--out", str(pdir)]), 0)
                rep = Report("Demo_1")
                verify_static(pdir, repo, None, rep)
        self.assertEqual(rep.stats["filas"], 2)
        return rep.errors.get("metodo_con_varias_ventanas", 0)

    def test_sobrecarga_const(self):
        self.assertEqual(self.ventanas(" const", ""), 0)

    def test_misma_firma_dos_veces(self):
        self.assertEqual(self.ventanas("", ""), 1)
        self.assertEqual(self.ventanas(" const", " const"), 1)


if __name__ == "__main__":
    unittest.main()
