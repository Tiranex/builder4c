"""Resultados que dependen del azar: registro en el raw y exclusion de los CSV."""

import csv
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pmt import build_dataset  # noqa: E402
from pmt.unstable_pairs import drop_short_timeouts, load_runs, register  # noqa: E402
from pmt.verify_dataset import Report, verify_static  # noqa: E402

SRC = "int f(int a) {\n" + "".join(f"    a = a + {i};\n" for i in range(1, 7)) + "    return a;\n}\n"
# test 1..3; mutante m en la linea m+1
RAW = {
    "mutants.log": "".join(f"{m}:AOR:+:-:src.c@f(int):{m + 1}:a + {m} |==> a - {m}\n"
                           for m in range(1, 7)),
    "testMap.csv": "TestNo,TestName\n1,ctest.d[a]\n2,ctest.d[b]\n3,ctest.d[c]\n",
    "covMap.csv": "TestNo,MutantNo\n" + "".join(
        f"{t},{m}\n" for m in range(1, 7) for t in (1, 2, 3)),
    # 1: kill firme (t1) y mezclado (t2); 2: solo mezclado -> no determinista;
    # 3: vivo; 4: vivo que otra pasada ve fallar; 5: kill que la verificacion
    # vio pasar, con otro firme; 6: vivo con un test mas lento que un limite
    "killMap.csv": "TestNo,MutantNo,[FAIL | TIME | EXC]\n1,1,FAIL\n2,1,TIME\n1,2,EXC\n"
                   "1,5,TIME\n2,5,FAIL\n",
    "kill.csv": "MutantNo,[FAIL | TIME | EXC | LIVE]\n1,FAIL\n2,EXC\n3,LIVE\n4,LIVE\n"
                "5,TIME\n6,LIVE\n",
    "rejudge.csv": "TestNo,MutantNo,Before,After,Runs\n"
                   "1,1,FAIL,FAIL,FAIL@0.1 FAIL@0.1\n2,1,TIME,TIME,PASS@57 TIME@60 TIME@60\n"
                   "3,1,FAIL,PASS,PASS@1 PASS@1 FAIL@1\n1,2,EXC,EXC,EXC@1 PASS@1 EXC@1\n"
                   "1,5,TIME,TIME,TIME@60 TIME@60\n3,6,TIME,PASS,PASS@100 PASS@100\n",
    "nondeterministic.csv": "MutantNo,Status,Runs\n2,KILLED,1: EXC PASS EXC\n",
    "meta.json": '{"project": "d", "version": "1"}',
}


class UnstableTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.repo, self.pdir = root / "repo", root / "d_1"
        self.raw = self.pdir / "raw"
        (self.repo / "src").mkdir(parents=True)
        self.raw.mkdir(parents=True)
        (self.repo / "src" / "c.c").write_text(SRC, encoding="utf-8")
        for name, text in RAW.items():
            (self.raw / name).write_text(text, encoding="utf-8", newline="")
        ver, sur = root / "v.jsonl", root / "s.jsonl"
        ver.write_text(json.dumps({"mutant": 5, "tests": {"1": [["PASS", -1]]}}) + "\n")
        sur.write_text("".join(json.dumps(r) + "\n" for r in (
            {"mutant": 4, "tests": {"1": [["PASS", 1], ["FAIL", 1]], "2": [["PASS", 1]]}},
            {"mutant": 6, "tests": {"3": [["TIME", 60], ["TIME", 60]]}},
            {"mutant": 99, "tests": {"1": [["PASS", 1], ["FAIL", 1]]}})))
        self.others = load_runs([f"verificacion={ver}", f"muestra={sur}"])

    def build(self):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            build_dataset.main(["--input", str(self.raw), "--project", "d", "--version", "1",
                                "--src-root", str(self.repo), "--keep-missing-source",
                                "--out", str(self.pdir)])
        with open(self.pdir / "d_1_results.csv", encoding="utf-8", newline="") as fh:
            return {r["Count"]: r for r in csv.DictReader(fh)}

    def errors(self):
        rep = Report("d_1")
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            verify_static(self.pdir, self.repo, None, rep)
        return {k: v for k, v in rep.errors.items() if "test_sources" not in k}

    def test_registro(self):
        fix = register(self.raw, self.others, True, "abc")
        self.assertEqual(fix["pares_excluidos"], {"KillingTests": 3, "PassingTests": 2})
        self.assertEqual(fix["mutantes_excluidos"], {"KILLED": 1, "SURVIVED": 1})
        self.assertEqual(fix["mutantes_excluidos_de_otras_pasadas"], [4])
        self.assertEqual(fix["pares_solo_vistos_en_otras_pasadas"], 2)
        rows = (self.raw / "unstable_pairs.csv").read_text(encoding="utf-8").splitlines()
        self.assertEqual(rows[1:], [
            "d,1,1,2,KillingTests,PASS@57 TIME@60 TIME@60,",
            "d,1,1,3,PassingTests,PASS@1 PASS@1 FAIL@1,",
            "d,1,2,1,KillingTests,EXC@1 PASS@1 EXC@1,",
            "d,1,4,1,PassingTests,,muestra: PASS@1 FAIL@1",
            "d,1,5,1,KillingTests,TIME@60 TIME@60,verificacion: PASS"])
        # lo ejecutado no cambia, y repetirlo da lo mismo
        for name in ("covMap.csv", "killMap.csv", "kill.csv", "mutants.log", "rejudge.csv"):
            self.assertEqual((self.raw / name).read_text(encoding="utf-8"), RAW[name])
        nd = (self.raw / "nondeterministic.csv").read_text(encoding="utf-8")
        self.assertIn("4,SURVIVED,1: muestra: PASS@1 FAIL@1", nd)
        again = register(self.raw, self.others, True, "abc")
        self.assertEqual(again["mutantes_excluidos"], fix["mutantes_excluidos"])
        self.assertEqual((self.raw / "nondeterministic.csv").read_text(encoding="utf-8"), nd)
        meta = json.loads((self.raw / "meta.json").read_text(encoding="utf-8"))
        self.assertEqual(len(meta["post_fixes"]), 1)

    def test_dataset_sin_lo_inestable(self):
        before = self.build()
        self.assertEqual(sorted(before), ["1", "3", "4", "5", "6"])   # el 2 ya estaba registrado
        register(self.raw, self.others, True)
        after = self.build()
        self.assertEqual(sorted(after), ["1", "3", "5", "6"])
        a, c = after["1"], after["5"]
        self.assertEqual((a["Status"], a["Label"]), ("KILLED", "1"))
        self.assertEqual(a["Tests"], a["KillingTests"])
        self.assertEqual(a["PassingTests"], "[]")
        # el par quitado no pasa a la otra lista
        self.assertEqual(len(eval(c["KillingTests"])), 1)
        self.assertEqual(len(eval(c["PassingTests"])), 1)
        for m in ("3", "6"):
            self.assertEqual(before[m], after[m])
        self.assertEqual(self.errors(), {})

    def test_la_verificacion_detecta_lo_que_falte_por_quitar(self):
        self.build()
        register(self.raw, self.others, True)      # registrado, CSV sin regenerar
        err = self.errors()
        self.assertEqual(err["mutante_no_determinista_en_el_dataset"], 1)
        self.assertEqual(err["KillingTests_distinto_de_killMap"], 2)
        self.build()
        p = self.raw / "unstable_pairs.csv"
        p.write_text("\n".join(l for l in p.read_text(encoding="utf-8").splitlines()
                               if not l.startswith("d,1,1,3")) + "\n", encoding="utf-8")
        self.assertEqual(self.errors()["par_inestable_sin_registrar"], 1)
        # una fila de menos
        res = self.pdir / "d_1_results.csv"
        lines = res.read_text(encoding="utf-8").splitlines()
        res.write_text("\n".join(lines[:-1]) + "\n", encoding="utf-8")
        self.assertEqual(self.errors()["mutante_cubierto_sin_fila"], 1)

    def test_status_sin_kill_firme_no_se_publica(self):
        register(self.raw, self.others, True)
        (self.raw / "nondeterministic.csv").write_text("MutantNo,Status,Runs\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            self.build()

    def test_time_por_limite_corto(self):
        self.assertEqual(drop_short_timeouts([("PASS", 100)], [("TIME", 60), ("FAIL", 1)]),
                         [("FAIL", 1)])
        self.assertEqual(drop_short_timeouts([("PASS", 57)], [("TIME", 60)]), [("TIME", 60)])


if __name__ == "__main__":
    unittest.main()
