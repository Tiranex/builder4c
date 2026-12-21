"""Comprueba la fiabilidad de las etiquetas de un raw ya generado, sobre un
checkout compilado de la misma version (el `repo/` de batch_projects).

  estabilidad  ejecuta cada test N veces SIN mutar y cuenta las que fallan.
               Un test que falla a veces sin mutar da kills al azar.
      python3 -m pmt.rejudge stability --raw <P>_<v>/raw --repo <work>/repo \\
          --runs 100 --workers 12 --out estabilidad.json

  tiempo       repite con un limite amplio los pares (test, mutante) que el
               raw da por TIME: si el test acaba pasando, el kill era solo un
               limite corto. Con --select all repite todos los kills, para
               volver a juzgarlos en otras condiciones (p. ej. net_isolation).
      python3 -m pmt.rejudge time --raw <P>_<v>/raw --repo <work>/repo \\
          --select only-time --limit 60 --runs 3 --workers 12 --out tiempo.jsonl

`time` escribe una linea JSON por mutante y, si se interrumpe, continua donde
estaba. No modifica el raw: los resultados se aplican con pmt.apply_rejudge.

Cada ejecucion guarda el veredicto (PASS/FAIL/EXC/TIME) y los segundos. Si la
propia suite corta los tests (tinytest, la de libevent: SIGALRM a los 30 s),
--suite-timeout S convierte en TIME los fallos que llegan a ese tiempo: el
test no fallo una comprobacion, se quedo colgado.
"""

import argparse
import csv
import json
import random
import statistics
import subprocess
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple

from .cpp_mutator import apply_mutant, generate_file_mutants
from .major_format import read_kill_map
from .verify_dataset import (build_command, load_mutation_config, mutant_lines,
                             raw_id, raw_test_map, run_test)

Run = Tuple[str, float]                  # (veredicto, segundos)


class ReplayEnv:
    """Comandos de test y aplicacion de mutantes de un raw sobre `repo`."""

    def __init__(self, raw: Path, repo: Path, suite_timeout: float = 0):
        self.raw, self.repo, self.suite_timeout = raw, repo, suite_timeout
        self.cfg = load_mutation_config(repo)
        self.ids = {no: raw_id(n) for no, n in raw_test_map(raw).items()}
        self.build_timeout = int(self.cfg.get("build_timeout_s", 1500))
        # las rutas del raw publicado son las del contenedor (/pmt_work)
        text = (raw / "ctest_tests.json").read_text(encoding="utf-8")
        work = str(repo.parent)
        text = text.replace(f"/pmt_work/{repo.parent.name}", work)
        self.cmds: Dict[str, List[str]] = {}
        self.wds: Dict[str, str] = {}
        self.envs: Dict[str, List[str]] = {}
        for t in json.loads(text).get("tests", []):
            self.cmds[t["name"]] = t.get("command") or []
            for prop in t.get("properties") or []:
                val = prop.get("value", "")
                if prop.get("name") == "WORKING_DIRECTORY":
                    self.wds[t["name"]] = val
                elif prop.get("name") == "ENVIRONMENT":
                    vals = val if isinstance(val, list) else str(val).split(";")
                    self.envs[t["name"]] = [str(v) for v in vals if "=" in str(v)]
        self.limits: Dict[int, int] = {}
        with open(raw / "test_timeouts.csv", encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh):
                self.limits[int(row["TestNo"])] = int(row["LimitSeconds"])
        self.locations: Dict[int, Tuple[int, int, str]] = {}
        with open(raw / "mutant_locations.csv", encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh):
                self.locations[int(row["MutantNo"])] = (
                    int(row["StartOff"]), int(row["EndOff"]), row["Replacement"])
        self.muts = mutant_lines(raw)
        self.src_by_class = {".".join(Path(s).with_suffix("").parts): s
                             for s in self.cfg["sources"]}

    def command(self, test_no: int, limit_s: int) -> str:
        tid = self.ids[test_no]
        expanded = "/" in tid and tid not in self.cmds and tid.split("/", 1)[0] in self.cmds
        return build_command(self.cfg, self.cmds, self.wds, tid, expanded, limit_s, self.envs)

    def run(self, test_no: int, limit_s: int) -> Run:
        t0 = time.time()
        # el margen cubre la espera de una franja de puertos (port_slots)
        v = run_test(self.command(test_no, limit_s), self.repo, limit_s + 60)
        secs = time.time() - t0
        if v == "FAIL" and self.suite_timeout and secs >= self.suite_timeout - 0.5:
            v = "TIME"
        return v, round(secs, 2)

    def run_many(self, jobs: Sequence[Tuple[int, int]], workers: int) -> List[Run]:
        """[(test, limite)] en paralelo, en el orden pedido."""
        with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
            return list(pool.map(lambda j: self.run(*j), jobs))

    def build(self) -> bool:
        return subprocess.run(self.cfg["build_cmd"], shell=True, cwd=self.repo,
                              capture_output=True, timeout=self.build_timeout).returncode == 0

    def source_of(self, mutant_no: int) -> Path:
        return self.repo / self.src_by_class[str(self.muts[mutant_no]["class"])]

    def mutated(self, mutant_no: int, original: str) -> str:
        """Texto del fichero con el mutante; exige una sola coincidencia."""
        m = self.muts[mutant_no]
        start, end, repl = self.locations[mutant_no]
        cands = [c for c in generate_file_mutants(
                     original, m["class"],
                     tuple(self.cfg.get("bool_literals") or ("true", "false")))
                 if (c.line, c.operator, c.before, c.after, c.start_off, c.end_off)
                 == (m["line"], m["op"], m["before"], m["after"], start, end)]
        texts = {apply_mutant(original, c) for c in cands}
        if len(texts) != 1:
            raise LookupError(f"mutante {mutant_no}: {len(cands)} candidatos")
        return texts.pop()


# ─────────────────────────────── estabilidad ──────────────────────────────

def summarize_runs(runs: Sequence[Run], limit_s: int) -> dict:
    """Resumen de las ejecuciones sin mutar de un test. `slow`: pasa, pero en
    mas tiempo que su limite durante la mutacion (alli habria sido TIME)."""
    bad = Counter(v for v, _ in runs if v != "PASS")
    ok = [s for v, s in runs if v == "PASS"]
    return {"runs": len(runs), "bad": dict(bad),
            "slow": sum(1 for s in ok if s > limit_s),
            "limit_s": limit_s,
            "median_s": round(statistics.median(ok), 3) if ok else None,
            "max_s": max(ok) if ok else None}


def stability(env: ReplayEnv, runs: int, workers: int, limit_s: int, out: Path,
              only: Optional[Set[int]] = None, seed: int = 1) -> dict:
    if not env.build():
        raise SystemExit("el build de linea base falla")
    tests = sorted(only or env.ids)
    by_test: Dict[int, List[Run]] = defaultdict(list)
    rng = random.Random(seed)
    for r in range(runs):
        order = tests[:]
        rng.shuffle(order)             # cada vuelta, con otros vecinos
        jobs = [(t, max(limit_s, env.limits[t])) for t in order]
        for t, res in zip(order, env.run_many(jobs, workers)):
            by_test[t].append(res)
        data = {"runs": r + 1, "workers": workers,
                "tests": {str(t): {"test": env.ids[t],
                                   **summarize_runs(by_test[t], env.limits[t])}
                          for t in tests}}
        out.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
        bad = sum(1 for t in data["tests"].values() if t["bad"] or t["slow"])
        print(f"{time.strftime('%T')} vuelta {r + 1}/{runs}: {bad} tests inestables", flush=True)
    return data


# ───────────────────────────────── tiempo ─────────────────────────────────

def select_pairs(kills: Sequence[Tuple[int, int, str]], mode: str,
                 skip_tests: Set[int] = frozenset()) -> Dict[int, List[int]]:
    """{mutante: [tests que lo matan]}, sin los de skip_tests. only-time:
    tests TIME de los mutantes cuyos kills son todos TIME; any-time: tests
    TIME de cualquier mutante; all: todos los kills."""
    by_mut: Dict[int, Dict[int, str]] = defaultdict(dict)
    for t, m, v in kills:
        if t not in skip_tests:
            by_mut[m][t] = v
    out = {}
    for m, ks in by_mut.items():
        timed = sorted(t for t, v in ks.items() if v == "TIME")
        if mode == "all":
            out[m] = sorted(ks)
        elif timed and (mode == "any-time" or len(timed) == len(ks)):
            out[m] = timed
    return out


def take_shard(targets: Dict[int, List[int]], shard: str) -> Dict[int, List[int]]:
    """Parte i/k de los mutantes, por MutantNo y no por posicion: asi las
    partes cubren todos los mutantes aunque cada una se lance con otra
    seleccion (p. ej. otra lista de --skip-tests)."""
    i, k = (int(x) for x in shard.split("/"))
    return {m: ts for m, ts in targets.items() if m % k == i}


def judge_mutant(run_batch, tests: Sequence[int], runs: int, confirm: str) -> Dict[int, List[Run]]:
    """Ejecuta los tests sobre el mutante ya compilado. Todos una vez; los que
    pasan se repiten hasta `runs` (un PASS quita un kill: tiene que ser
    firme). Los que no pasan: confirm=all los repite todos; confirm=one, solo
    hasta que un test no pase en ninguna de sus ejecuciones (basta un kill
    firme para que el mutante este muerto); confirm=none, ninguno."""
    res: Dict[int, List[Run]] = {t: [r] for t, r in zip(tests, run_batch(list(tests)))}
    again = [t for t in tests if res[t][0][0] == "PASS" or confirm == "all"]
    for _ in range(runs - 1):          # por vueltas: nunca dos copias del mismo test a la vez
        for t, r in zip(again, run_batch(again)):
            res[t].append(r)
    if confirm == "one":
        # primero los que fallan antes: confirmarlos cuesta menos
        for t in sorted((t for t in tests if res[t][0][0] != "PASS"),
                        key=lambda t: res[t][0][1]):
            for _ in range(runs - 1):
                res[t] += run_batch([t])
            if all(v != "PASS" for v, _ in res[t]):
                break
    return res


def rejudge_time(env: ReplayEnv, targets: Dict[int, List[int]], runs: int, workers: int,
                 limit_s: int, confirm: str, out: Path) -> None:
    done = set()
    if out.is_file():
        done = {json.loads(l)["mutant"] for l in out.read_text(encoding="utf-8").splitlines()}
    todo = [m for m in sorted(targets) if m not in done]
    print(f"{len(targets)} mutantes ({len(done)} ya hechos), "
          f"{sum(len(targets[m]) for m in todo)} pares", flush=True)
    t0 = time.time()

    def batch(tests: List[int]) -> List[Run]:
        return env.run_many([(t, max(limit_s, env.limits[t])) for t in tests], workers)

    with open(out, "a", encoding="utf-8") as fh:
        for i, no in enumerate(todo):
            path = env.source_of(no)
            original = path.read_text(encoding="utf-8")
            rec = {"mutant": no}
            try:
                path.write_text(env.mutated(no, original), encoding="utf-8")
                if not env.build():
                    rec["error"] = "no compila"
                else:
                    res = judge_mutant(batch, targets[no], runs, confirm)
                    rec["tests"] = {str(t): r for t, r in res.items()}
            except LookupError as exc:
                rec["error"] = str(exc)
            finally:
                path.write_text(original, encoding="utf-8")
            fh.write(json.dumps(rec) + "\n")
            fh.flush()
            firsts = Counter(r[0][0] for r in rec.get("tests", {}).values())
            print(f"{time.strftime('%T')} {i + 1}/{len(todo)} #{no} "
                  f"{rec.get('error') or dict(firsts)} ({time.time() - t0:.0f}s)", flush=True)
    env.build()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    sub = ap.add_subparsers(dest="mode", required=True)
    for name in ("stability", "time"):
        p = sub.add_parser(name)
        p.add_argument("--raw", required=True, type=Path)
        p.add_argument("--repo", required=True, type=Path)
        p.add_argument("--out", required=True, type=Path)
        p.add_argument("--runs", type=int, default=3)
        p.add_argument("--workers", type=int, default=1)
        p.add_argument("--limit", type=int, default=60, help="limite minimo por test (s)")
        p.add_argument("--suite-timeout", type=float, default=0)
        if name == "stability":
            p.add_argument("--tests", type=Path, help="fichero con los TestNo (defecto: todos)")
        else:
            p.add_argument("--select", choices=("only-time", "any-time", "all"), default="only-time")
            p.add_argument("--confirm", choices=("all", "one", "none"), default="one")
            p.add_argument("--mutants", type=Path, help="fichero con los MutantNo a repetir")
            p.add_argument("--skip-tests", type=Path, help="fichero con los TestNo excluidos")
            p.add_argument("--shard", default="0/1", help="i/k: solo una parte de los mutantes")
    args = ap.parse_args(argv)
    env = ReplayEnv(args.raw, args.repo.expanduser().resolve(), args.suite_timeout)

    def numbers(path: Optional[Path]) -> Set[int]:
        return {int(x) for x in path.read_text(encoding="utf-8").split()} if path else set()

    if args.mode == "stability":
        stability(env, args.runs, args.workers, args.limit, args.out, numbers(args.tests))
        return 0
    targets = select_pairs(read_kill_map(args.raw / "killMap.csv"), args.select,
                           numbers(args.skip_tests))
    if args.mutants:
        wanted = numbers(args.mutants)
        targets = {m: t for m, t in targets.items() if m in wanted}
    targets = take_shard(targets, args.shard)
    rejudge_time(env, targets, args.runs, args.workers, args.limit, args.confirm, args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
