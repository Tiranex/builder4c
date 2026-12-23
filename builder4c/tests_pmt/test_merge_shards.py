"""Fusion de las partes de --shard i/k (pmt.merge_shards)."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pmt.append_raw import AppendError  # noqa: E402
from pmt.major_format import read_cov_map, read_kill_map, read_mutants_log  # noqa: E402
from pmt.merge_shards import merge_shards  # noqa: E402
from pmt.mutation_runner import parse_shard  # noqa: E402
from test_append_raw import META, write_raw  # noqa: E402

TESTS = ["b[t.a]", "b[t.b]"]


def part(root, i, k, tests=TESTS, **extra):
    meta = {**META, "shard": f"{i}/{k}", "candidates": 3, "discarded_no_compile": 2,
            "discarded_budget": 0, "partial": False, "partial_reason": "", **extra}
    write_raw(root / f"p{i}", [f"1:ROR:<:<=:src.a@f(int):{i}:a < b |==> a <= b"], tests,
              [(1, 1), (2, 1)], [(tests.index("b[t.b]") + 1, 1, "FAIL")], [(1, "FAIL")],
              [(1, "src/a.c", 30 * i, 30 * i + 1, "<=")], meta)
    return root / f"p{i}"


class MergeShards(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_suma_y_renumera(self):
        # la parte 2 lista los tests en otro orden
        parts = [part(self.root, 1, 3), part(self.root, 2, 3, TESTS[::-1]),
                 part(self.root, 3, 3)]
        meta = merge_shards(parts, self.root / "out")
        self.assertEqual((meta["candidates"], meta["discarded_no_compile"]), (9, 6))
        self.assertEqual((meta["shards"], meta["shard"]), (3, None))
        self.assertNotIn("appended", meta)
        muts = read_mutants_log(self.root / "out" / "mutants.log")
        self.assertEqual({n: m.line for n, m in muts.items()}, {1: 1, 2: 2, 3: 3})
        self.assertEqual(len(read_cov_map(self.root / "out" / "covMap.csv")), 6)
        self.assertEqual(sorted(read_kill_map(self.root / "out" / "killMap.csv")),
                         [(2, 1, "FAIL"), (2, 2, "FAIL"), (2, 3, "FAIL")])

    def test_falta_una_parte(self):
        with self.assertRaises(AppendError):
            merge_shards([part(self.root, 1, 3), part(self.root, 2, 3)], self.root / "out")

    def test_tests_distintos(self):
        with self.assertRaises(AppendError):
            merge_shards([part(self.root, 1, 2), part(self.root, 2, 2, ["b[t.b]"])],
                         self.root / "out")

    def test_inestable_rojo_en_una_parte(self):
        # t.b mata en la parte 1 y no paso la linea base de la 2
        parts = [part(self.root, 1, 2), part(self.root, 2, 2)]
        self.quitar_b(parts[1])
        for p in parts:
            n = len((p / "testMap.csv").read_text(encoding="utf-8").splitlines()) - 1
            (p / "test_timeouts.csv").write_text(
                "TestNo,BaselineSeconds,LimitSeconds\n"
                + "".join(f"{i},0.1,3\n" for i in range(1, n + 1)), encoding="utf-8")
        with self.assertRaises(AppendError):
            merge_shards(parts, self.root / "out")
        meta = merge_shards(parts, self.root / "out", {"t.b": "inestable", "otro": "x"})
        self.assertEqual(meta["tests_quitados_al_fusionar"], {"t.b": "inestable"})
        self.assertEqual(meta["tests"], 1)
        self.assertEqual(read_kill_map(self.root / "out" / "killMap.csv"), [])
        self.assertEqual((self.root / "out" / "kill.csv").read_text(encoding="utf-8")
                         .split()[-2:], ["1,LIVE", "2,LIVE"])
        # las partes originales no se tocan
        self.assertEqual(len(read_kill_map(parts[0] / "killMap.csv")), 1)

    @staticmethod
    def quitar_b(raw):
        (raw / "testMap.csv").write_text("TestNo,TestName\n1,b[t.a]\n", encoding="utf-8")
        (raw / "covMap.csv").write_text("TestNo,MutantNo\n1,1\n", encoding="utf-8")
        (raw / "killMap.csv").write_text("TestNo,MutantNo,[FAIL | TIME | EXC]\n", encoding="utf-8")
        (raw / "kill.csv").write_text("MutantNo,[FAIL | TIME | EXC | LIVE]\n1,LIVE\n", encoding="utf-8")

    def test_parcial_se_propaga(self):
        meta = merge_shards([part(self.root, 1, 2),
                             part(self.root, 2, 2, partial=True, partial_reason="tope")],
                            self.root / "out")
        self.assertTrue(meta["partial"])
        self.assertIn("parte 2/2", meta["partial_reason"])


class ParseShard(unittest.TestCase):
    def test_valores(self):
        self.assertIsNone(parse_shard(""))
        self.assertEqual(parse_shard("2/3"), (2, 3))
        for bad in ("0/3", "4/3", "x"):
            with self.assertRaises(ValueError):
                parse_shard(bad)


if __name__ == "__main__":
    unittest.main()
