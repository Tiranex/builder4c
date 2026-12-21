import json
import tempfile
import unittest
from pathlib import Path

from pmt.apply_rejudge import apply, decide, load_results, replace_results, stability_of

FILES = {
    "testMap.csv": "TestNo,TestName\n1,ctest.p[a/x]\n2,ctest.p[a/y]\n3,ctest.p[a/red]\n",
    "covMap.csv": "TestNo,MutantNo\n1,1\n2,1\n3,1\n1,2\n3,2\n3,3\n2,4\n",
    "killMap.csv": "TestNo,MutantNo,[FAIL | TIME | EXC]\n1,1,TIME\n2,1,TIME\n3,2,FAIL\n3,3,EXC\n2,4,TIME\n",
    "kill.csv": "MutantNo,[FAIL | TIME | EXC | LIVE]\n1,TIME\n2,FAIL\n3,EXC\n4,TIME\n",
    "mutants.log": "".join(f"{i}:LVR:0:POS:f@g(int):{i}:0 |==> 1\n" for i in (1, 2, 3, 4)),
    "mutant_locations.csv": "MutantNo,File,StartOff,EndOff,Replacement\n"
                            + "".join(f"{i},f.c,{i},{i + 1},1\n" for i in (1, 2, 3, 4)),
    "test_sources.csv": "TestNo,TestName\n1,a/x\n2,a/y\n3,a/red\n",
    "test_timeouts.csv": "TestNo,BaselineSeconds,LimitSeconds\n1,0.01,3\n2,9.0,92\n3,0.01,3\n",
    "summary.csv": "MutantsGenerated,MutantsCovered,MutantsKilled,MutantsLive,"
                   "RuntimePreprocSeconds,RuntimeAnalysisSeconds\n4,4,4,0,1.00,2.00\n",
    "meta.json": '{"tests": 3}',
}
PASS3 = [["PASS", 5.0]] * 3
RESULTS = {(1, 1): PASS3, (2, 1): [["FAIL", 15.0]] * 3, (2, 4): PASS3}


class DecideTest(unittest.TestCase):
    def test_mayoria(self):
        self.assertEqual(decide(PASS3), "PASS")
        self.assertEqual(decide([["FAIL", 1]]), "FAIL")
        self.assertEqual(decide([["PASS", 1], ["TIME", 60], ["TIME", 60]]), "TIME")
        self.assertEqual(decide([["TIME", 60], ["PASS", 1], ["PASS", 1]]), "PASS")


class StabilityTest(unittest.TestCase):
    def test_un_kill_firme_basta(self):
        firme, mixto = [["TIME", 60]] * 3, [["PASS", 1], ["FAIL", 1], ["FAIL", 1]]
        self.assertEqual(stability_of("TIME", {1: firme, 2: mixto}, {}), "")
        self.assertEqual(stability_of("TIME", {1: mixto}, {}), "no_determinista")
        self.assertEqual(stability_of("TIME", {1: mixto, 2: [["TIME", 60]]}, {}), "pendiente")
        self.assertEqual(stability_of("FAIL", {1: []}, {}), "")       # no reejecutado
        self.assertEqual(stability_of("LIVE", {}, {1: PASS3}), "")


class ApplyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.raw = Path(self.tmp.name)
        for name, text in FILES.items():
            (self.raw / name).write_text(text, encoding="utf-8", newline="")

    def read(self, name):
        return (self.raw / name).read_text(encoding="utf-8").split("\n")[1:-1]

    def test_exclusion_y_veredictos_nuevos(self):
        fix = apply(self.raw, {"a/red": "motivo"}, RESULTS, "any-time", 60, True, "abc")
        self.assertEqual(self.read("testMap.csv"), ["1,ctest.p[a/x]", "2,ctest.p[a/y]"])
        # el 3 solo lo cubria el test excluido; los demas conservan su numero
        self.assertEqual(self.read("kill.csv"), ["1,FAIL", "2,LIVE", "4,LIVE"])
        self.assertEqual(self.read("killMap.csv"), ["2,1,FAIL"])
        self.assertEqual([l.split(",")[0] for l in self.read("mutant_locations.csv")],
                         ["1", "2", "4"])
        self.assertEqual(self.read("test_timeouts.csv"), ["1,0.01,60", "2,9.0,92"])
        self.assertEqual(self.read("summary.csv")[0].split(",")[:4], ["3", "3", "1", "2"])
        self.assertEqual(fix["mutantes_sin_cobertura_quitados"], [3])
        self.assertEqual((fix["mutantes_a_SURVIVED"], fix["mutantes_a_SURVIVED_por_exclusion"]),
                         (2, 1))
        meta = json.loads((self.raw / "meta.json").read_text(encoding="utf-8"))
        self.assertEqual((meta["tests"], len(meta["post_fixes"])), (2, 1))

    def test_faltan_pares(self):
        with self.assertRaises(SystemExit):
            apply(self.raw, {}, {(1, 1): PASS3}, "any-time", 60, False)

    def test_kill_sin_repetir_queda_pendiente(self):
        res = {**RESULTS, (2, 1): [["FAIL", 15.0]]}
        out = self.raw / "pend.txt"
        fix = apply(self.raw, {}, res, "any-time", 60, False, "", out)
        self.assertEqual((fix["mutantes_por_confirmar"], out.read_text()), (1, "1\n"))
        with self.assertRaises(SystemExit):
            apply(self.raw, {}, res, "any-time", 60, True)

    def test_mutantes_no_deterministas(self):
        mix = [["PASS", 1], ["TIME", 60], ["TIME", 60]]
        res = {(1, 1): PASS3, (2, 1): mix, (2, 4): [["TIME", 60], ["PASS", 1], ["PASS", 1]]}
        fix = apply(self.raw, {}, res, "any-time", 60, True)
        self.assertEqual(fix["mutantes_no_deterministas"], {"KILLED": 1, "SURVIVED": 1})
        self.assertEqual(self.read("nondeterministic.csv"),
                         ["1,KILLED,1: PASS PASS PASS; 2: PASS TIME TIME",
                          "4,SURVIVED,2: TIME PASS PASS"])

    def test_confirmacion_con_limite_mayor(self):
        colgado = [["TIME", 60.0]]
        res = {(1, 1): colgado, (2, 1): colgado, (2, 4): colgado * 3}
        conf = {(1, 1): [["TIME", 180.0]],              # sigue colgado: kill firme
                (2, 4): [["PASS", 50.0]] * 3}           # solo era lento
        fix = apply(self.raw, {}, res, "any-time", 60, True, confirm=conf, confirm_limit_s=180)
        self.assertEqual(self.read("kill.csv"), ["1,TIME", "2,FAIL", "3,EXC", "4,LIVE"])
        self.assertEqual(fix["confirmacion"], {"limite_s": 180, "mutantes": 2,
                                               "kills_quitados": 1, "mutantes_a_SURVIVED": [4]})
        self.assertEqual(self.read("test_timeouts.csv"), ["1,0.01,60", "2,9.0,180", "3,0.01,60"])
        self.assertEqual(self.read("nondeterministic.csv"), [])

    def test_sin_write_no_toca_nada(self):
        apply(self.raw, {"a/red": "m"}, RESULTS, "any-time", 60, False)
        for name, text in FILES.items():
            self.assertEqual((self.raw / name).read_text(encoding="utf-8"), text)


class LoadResultsTest(unittest.TestCase):
    def test_un_par_en_dos_ficheros_suma_sus_ejecuciones(self):
        with tempfile.TemporaryDirectory() as d:
            a, b = Path(d) / "r.0.jsonl", Path(d) / "r.2.jsonl"
            a.write_text(json.dumps({"mutant": 7, "tests": {"5": [["EXC", 0.1]] * 3}}) + "\n",
                         encoding="utf-8")
            b.write_text(json.dumps({"mutant": 7, "tests": {"5": PASS3, "6": PASS3}}) + "\n",
                         encoding="utf-8")
            res = load_results([a, b])
        self.assertEqual(res[(5, 7)], [["EXC", 0.1]] * 3 + PASS3)
        self.assertEqual(res[(6, 7)], PASS3)
        self.assertEqual(decide(res[(5, 7)]), "PASS")
        # el par queda mezclado: el mutante no puede salir como estado firme
        self.assertEqual(stability_of("LIVE", {}, {5: res[(5, 7)]}), "no_determinista")


    def test_replace_sustituye_las_ejecuciones_del_par(self):
        old = {(5, 7): [["FAIL", 0.2]] * 3, (6, 7): PASS3}
        res = replace_results(old, {(5, 7): PASS3})
        self.assertEqual(res[(5, 7)], PASS3)
        self.assertEqual(res[(6, 7)], PASS3)
        self.assertEqual(old[(5, 7)], [["FAIL", 0.2]] * 3)


if __name__ == "__main__":
    unittest.main()
