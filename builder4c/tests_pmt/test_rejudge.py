import unittest

from pmt.rejudge import judge_mutant, select_pairs, summarize_runs, take_shard


class SelectPairsTest(unittest.TestCase):
    KILLS = [(1, 10, "TIME"), (2, 10, "TIME"), (1, 11, "TIME"), (3, 11, "FAIL"), (3, 12, "EXC")]

    def test_only_time_excluye_los_que_mata_otro_veredicto(self):
        self.assertEqual(select_pairs(self.KILLS, "only-time"), {10: [1, 2]})

    def test_any_time_solo_devuelve_los_pares_time(self):
        self.assertEqual(select_pairs(self.KILLS, "any-time"), {10: [1, 2], 11: [1]})

    def test_all_devuelve_todos_los_kills(self):
        self.assertEqual(select_pairs(self.KILLS, "all"), {10: [1, 2], 11: [1, 3], 12: [3]})

    def test_un_test_excluido_no_cuenta_como_kill(self):
        # sin el test 3, el mutante 11 pasa a depender solo de un TIME
        self.assertEqual(select_pairs(self.KILLS, "only-time", {3}), {10: [1, 2], 11: [1]})
        self.assertEqual(select_pairs(self.KILLS, "only-time", {1, 2}), {})


class JudgeMutantTest(unittest.TestCase):
    def judge(self, script, confirm, runs=3):
        """script: {test: [veredictos sucesivos]}."""
        calls = {t: 0 for t in script}

        def batch(tests):
            out = []
            for t in tests:
                out.append((script[t][calls[t]], 1.0 * t))
                calls[t] += 1
            return out
        res = judge_mutant(batch, sorted(script), runs, confirm)
        return {t: [v for v, _ in r] for t, r in res.items()}

    def test_los_pass_se_repiten_y_los_kills_solo_hasta_uno_firme(self):
        res = self.judge({1: ["PASS"] * 3, 2: ["TIME"] * 3, 3: ["TIME"] * 3}, "one")
        self.assertEqual([len(res[t]) for t in (1, 2, 3)], [3, 3, 1])

    def test_si_el_kill_no_es_firme_se_prueba_el_siguiente(self):
        res = self.judge({2: ["TIME", "PASS", "TIME"], 3: ["FAIL"] * 3}, "one")
        self.assertEqual(res, {2: ["TIME", "PASS", "TIME"], 3: ["FAIL"] * 3})

    def test_confirm_all(self):
        res = self.judge({1: ["PASS"] * 3, 2: ["TIME"] * 3, 3: ["FAIL"] * 3}, "all")
        self.assertTrue(all(len(r) == 3 for r in res.values()))


class TakeShardTest(unittest.TestCase):
    def test_las_partes_cubren_todo_aunque_cambie_la_seleccion(self):
        todos = {m: [1] for m in range(1, 40)}
        sin_algunos = {m: t for m, t in todos.items() if m not in (2, 9, 10)}
        partes = [take_shard(sin_algunos, "0/3"), take_shard(todos, "1/3"),
                  take_shard(todos, "2/3")]
        vistos = [m for p in partes for m in p]
        self.assertEqual(len(vistos), len(set(vistos)))
        self.assertLessEqual(set(sin_algunos), set(vistos))


class SummarizeRunsTest(unittest.TestCase):
    def test_lento_y_rojo(self):
        s = summarize_runs([("PASS", 0.1), ("PASS", 4.0), ("FAIL", 0.2), ("TIME", 60.0)], 3)
        self.assertEqual((s["bad"], s["slow"], s["max_s"]), ({"FAIL": 1, "TIME": 1}, 1, 4.0))


if __name__ == "__main__":
    unittest.main()
