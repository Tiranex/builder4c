"""Correcciones de un raw ya generado (pmt.fix_raw).

    python3 -m unittest discover -s tests_pmt -v
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pmt.fix_raw import fix_methods, fix_repeated_tests, main  # noqa: E402
from pmt.major_format import (read_cov_map, read_kill_map,  # noqa: E402
                              read_mutants_log, read_test_map)

SRC = '''\
template <> struct acc<float> {
  static int mul(int u) { return u * 2; }
};
template <> struct acc<double> {
  static int mul(int u) { return u * 3; }
};
'''


class FixRaw(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        (root / "src").mkdir()
        (root / "src" / "a.h").write_text(SRC, encoding="utf-8")
        self.root = root
        raw = self.raw = root / "raw"
        raw.mkdir()
        (raw / "meta.json").write_text(json.dumps({"sources": ["src/a.h"], "tests": 4}),
                                       encoding="utf-8")
        (raw / "mutants.log").write_text(
            "1:AOR:*(int,int):/(int,int):src.a@acc::mul(int):2:u * 2 |==> u / 2\n"
            "2:AOR:*(int,int):/(int,int):src.a@acc::mul(int):5:u * 3 |==> u / 3\n",
            encoding="utf-8")
        # el test 2 y el 4 son el mismo (nombre repetido)
        (raw / "testMap.csv").write_text(
            "TestNo,TestName\n1,b[x/S.A]\n2,b[x/S.U]\n3,b[x/S.B]\n4,b[x/S.U]\n",
            encoding="utf-8")
        (raw / "covMap.csv").write_text(
            "TestNo,MutantNo\n1,1\n4,1\n4,1\n3,2\n4,2\n4,2\n", encoding="utf-8")
        (raw / "killMap.csv").write_text(
            "TestNo,MutantNo,[FAIL | TIME | EXC]\n4,1,FAIL\n4,1,FAIL\n3,2,EXC\n",
            encoding="utf-8")
        (raw / "test_sources.csv").write_text(
            "TestNo,TestName,TestFile\n1,x/S.A,t.cc\n3,x/S.B,t.cc\n4,x/S.U,u.cc\n",
            encoding="utf-8")
        (raw / "test_timeouts.csv").write_text(
            "TestNo,BaselineSeconds,LimitSeconds\n1,0.1,30\n2,0.2,30\n3,0.3,30\n4,0.2,30\n",
            encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_dry_run_changes_nothing(self):
        before = (self.raw / "mutants.log").read_text(encoding="utf-8")
        changed = fix_methods(self.raw, self.root, write=False)
        self.assertEqual(sum(changed.values()), 2)
        self.assertEqual(fix_repeated_tests(self.raw, write=False)["tests_repetidos"], 1)
        self.assertEqual((self.raw / "mutants.log").read_text(encoding="utf-8"), before)

    def test_write(self):
        main(["--raw", str(self.raw), "--src-root", str(self.root), "--write",
              "--tool-commit", "abc"])
        muts = read_mutants_log(self.raw / "mutants.log")
        self.assertEqual(muts[1].method, "acc<float>::mul(int)")
        self.assertEqual(muts[2].method, "acc<double>::mul(int)")
        # S.U conserva el numero 2 (su primera aparicion) y S.B sigue en 3
        self.assertEqual(read_test_map(self.raw / "testMap.csv"),
                         {1: "b[x/S.A]", 2: "b[x/S.U]", 3: "b[x/S.B]"})
        self.assertEqual(read_cov_map(self.raw / "covMap.csv"),
                         [(1, 1), (2, 1), (2, 2), (3, 2)])
        self.assertEqual(read_kill_map(self.raw / "killMap.csv"),
                         [(2, 1, "FAIL"), (3, 2, "EXC")])
        ts = (self.raw / "test_sources.csv").read_text(encoding="utf-8").splitlines()
        self.assertEqual(ts[1:], ["1,x/S.A,t.cc", "2,x/S.U,u.cc", "3,x/S.B,t.cc"])
        tt = (self.raw / "test_timeouts.csv").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(tt), 4)
        meta = json.loads((self.raw / "meta.json").read_text(encoding="utf-8"))
        self.assertEqual(meta["tests"], 3)
        self.assertEqual([f["fix"] for f in meta["post_fixes"]],
                         ["metodos", "tests_repetidos"])
        # idempotente
        self.assertEqual(sum(fix_methods(self.raw, self.root, write=True).values()), 0)
        self.assertEqual(fix_repeated_tests(self.raw, write=True), {})


if __name__ == "__main__":
    unittest.main()
