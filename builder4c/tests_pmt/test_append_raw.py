"""Ampliacion de un raw con los mutantes de otra ejecucion (pmt.append_raw).

    python3 -m unittest discover -s tests_pmt -v
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pmt.append_raw import AppendError, append_raw, main  # noqa: E402
from pmt.major_format import (read_cov_map, read_kill_map,  # noqa: E402
                              read_mutants_log, read_test_map)

META = {"commit": "abc", "sources": ["src/a.c"], "tests": 3, "tool_commit": "t1"}


def write_raw(raw: Path, mutants, tests, cov, kill, status, locs, meta=None):
    raw.mkdir(parents=True)
    (raw / "meta.json").write_text(json.dumps(meta or META), encoding="utf-8")
    (raw / "mutants.log").write_text("".join(m + "\n" for m in mutants), encoding="utf-8")
    (raw / "testMap.csv").write_text(
        "TestNo,TestName\n" + "".join(f"{i},{t}\n" for i, t in enumerate(tests, 1)),
        encoding="utf-8")
    (raw / "covMap.csv").write_text(
        "TestNo,MutantNo\n" + "".join(f"{t},{m}\n" for t, m in cov), encoding="utf-8")
    (raw / "killMap.csv").write_text(
        "TestNo,MutantNo,[FAIL | TIME | EXC]\n"
        + "".join(f"{t},{m},{v}\n" for t, m, v in kill), encoding="utf-8")
    (raw / "kill.csv").write_text(
        "MutantNo,[FAIL | TIME | EXC | LIVE]\n"
        + "".join(f"{m},{s}\n" for m, s in status), encoding="utf-8")
    (raw / "mutant_locations.csv").write_text(
        "MutantNo,File,StartOff,EndOff,Replacement\n"
        + "".join(",".join(map(str, r)) + "\n" for r in locs), encoding="utf-8")
    (raw / "summary.csv").write_text(
        "MutantsGenerated,MutantsCovered,MutantsKilled,MutantsLive,"
        "RuntimePreprocSeconds,RuntimeAnalysisSeconds\n0,0,0,0,10.0,100.0\n",
        encoding="utf-8")
    (raw / "test_sources.csv").write_text("TestNo,TestName\n1,x\n", encoding="utf-8")


class AppendRaw(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = self.root = Path(self.tmp.name)
        tests = ["b[t.a]", "b[t.b]", "b[t.c]"]
        write_raw(root / "base",
                  ["1:ROR:<:<=:src.a@f(int):3:a < b |==> a <= b",
                   "2:AOR:+:-:src.a@f(int):4:a + b |==> a - b"],
                  tests, [(1, 1), (2, 1), (3, 2)], [(2, 1, "FAIL")],
                  [(1, "FAIL"), (2, "LIVE")],
                  [(1, "src/a.c", 30, 31, "<="), (2, "src/a.c", 50, 51, "-")])
        # la ampliacion lista los tests en otro orden (otra numeracion)
        write_raw(root / "add",
                  ["1:LOR:&:|:src.a@f(int):5:a & b |==> a | b",
                   "2:SOR:<<:>>:src.a@f(int):6:a << 1 |==> a >> 1"],
                  [tests[2], tests[0], tests[1]], [(1, 1), (3, 1), (2, 2)],
                  [(3, 1, "EXC")], [(1, "EXC"), (2, "LIVE")],
                  [(1, "src/a.c", 70, 71, "|"), (2, "src/a.c", 90, 92, ">>")],
                  {**META, "tool_commit": "t2", "operators": ["LOR", "SOR"],
                   "candidates": 3, "discarded_no_compile": 1})

    def tearDown(self):
        self.tmp.cleanup()

    def test_mutants_are_appended_with_new_numbers(self):
        out = self.root / "out"
        entry = append_raw(self.root / "base", self.root / "add", out)
        muts = read_mutants_log(out / "mutants.log")
        self.assertEqual(sorted(muts), [1, 2, 3, 4])
        self.assertEqual(muts[3].operator, "LOR")
        self.assertEqual(muts[4].operator, "SOR")
        self.assertEqual(entry["mutants"], 2)
        self.assertEqual(entry["first_mutant_no"], 3)
        self.assertEqual(entry["operators"], ["LOR", "SOR"])

    def test_tests_keep_base_numbering(self):
        out = self.root / "out"
        append_raw(self.root / "base", self.root / "add", out)
        self.assertEqual(read_test_map(out / "testMap.csv"),
                         read_test_map(self.root / "base" / "testMap.csv"))
        cov = read_cov_map(out / "covMap.csv")
        # add: test 1 (= t.c -> 3) y 3 (= t.b -> 2) cubren el 1 (-> 3);
        # test 2 (= t.a -> 1) cubre el 2 (-> 4)
        self.assertIn((3, 3), cov)
        self.assertIn((2, 3), cov)
        self.assertIn((1, 4), cov)
        self.assertEqual(read_kill_map(out / "killMap.csv"),
                         [(2, 1, "FAIL"), (2, 3, "EXC")])
        kill = (out / "kill.csv").read_text(encoding="utf-8").splitlines()
        self.assertEqual(kill[1:], ["1,FAIL", "2,LIVE", "3,EXC", "4,LIVE"])
        locs = (out / "mutant_locations.csv").read_text(encoding="utf-8").splitlines()
        self.assertEqual(locs[-1], "4,src/a.c,90,92,>>")
        self.assertTrue((out / "test_sources.csv").is_file())

    def test_meta_and_summary(self):
        out = self.root / "out"
        append_raw(self.root / "base", self.root / "add", out)
        meta = json.loads((out / "meta.json").read_text(encoding="utf-8"))
        self.assertEqual(meta["tool_commit"], "t1")
        self.assertEqual(meta["appended"][0]["tool_commit"], "t2")
        self.assertEqual(meta["appended"][0]["discarded_no_compile"], 1)
        summary = (out / "summary.csv").read_text(encoding="utf-8").splitlines()[1]
        self.assertEqual(summary.split(",")[:4], ["4", "4", "2", "2"])

    def test_test_mismatch_stops_unless_allowed(self):
        add = self.root / "add"
        (add / "testMap.csv").write_text(
            "TestNo,TestName\n1,b[t.c]\n2,b[t.a]\n3,b[t.z]\n", encoding="utf-8")
        with self.assertRaises(AppendError):
            append_raw(self.root / "base", add, self.root / "out")
        entry = append_raw(self.root / "base", add, self.root / "out2",
                           allow_test_mismatch=True)
        self.assertEqual(entry["tests_not_in_base"], 1)
        self.assertEqual(entry["tests_missing_from_add"], 1)
        # el kill del mutante 1 venia del test sin pareja: queda LIVE
        kill = (self.root / "out2" / "kill.csv").read_text(encoding="utf-8").splitlines()
        self.assertIn("3,LIVE", kill)

    def test_uncovered_after_mismatch_is_dropped(self):
        add = self.root / "add"
        (add / "testMap.csv").write_text(
            "TestNo,TestName\n1,b[t.c]\n2,b[t.z]\n3,b[t.b]\n", encoding="utf-8")
        entry = append_raw(self.root / "base", add, self.root / "out",
                           allow_test_mismatch=True)
        self.assertEqual(entry["dropped_uncovered"], 1)
        self.assertEqual(sorted(read_mutants_log(self.root / "out" / "mutants.log")),
                         [1, 2, 3])

    def test_overlapping_mutants_are_rejected(self):
        add = self.root / "add"
        (add / "mutant_locations.csv").write_text(
            "MutantNo,File,StartOff,EndOff,Replacement\n1,src/a.c,30,31,<=\n"
            "2,src/a.c,90,92,>>\n", encoding="utf-8")
        (add / "mutants.log").write_text(
            "1:ROR:<:<=:src.a@f(int):3:a < b |==> a <= b\n"
            "2:SOR:<<:>>:src.a@f(int):6:a << 1 |==> a >> 1\n", encoding="utf-8")
        with self.assertRaises(AppendError):
            append_raw(self.root / "base", add, self.root / "out")

    def test_different_commit_is_rejected(self):
        add = self.root / "add"
        (add / "meta.json").write_text(json.dumps({**META, "commit": "zzz"}),
                                       encoding="utf-8")
        with self.assertRaises(AppendError):
            append_raw(self.root / "base", add, self.root / "out")

    def test_cli_refuses_to_overwrite_inputs(self):
        self.assertEqual(main(["--base", str(self.root / "base"), "--add",
                               str(self.root / "add"), "--out",
                               str(self.root / "base")]), 2)


if __name__ == "__main__":
    unittest.main()
