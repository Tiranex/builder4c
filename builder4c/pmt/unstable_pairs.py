"""Registra en el raw los resultados que dependen del azar, para que
pmt.build_dataset los deje fuera de los CSV del dataset.

  python3 -m pmt.unstable_pairs --raw <P>_<v>/raw \\
      [--runs verificacion=v.jsonl muestra=s.jsonl] [--tool-commit abc] [--write]

Un par (test, mutante) es inestable si entre todas sus ejecuciones con el
mutante puesto hay alguna que pasa y alguna que no. Las ejecuciones salen de
rejudge.csv (pmt.apply_rejudge) y de --runs: otras pasadas sobre el mismo raw
(`etiqueta=fichero`, con el formato de salida de `pmt.rejudge time`).

  unstable_pairs.csv     un par inestable por fila: en que lista estaba
                         (KillingTests o PassingTests) y sus ejecuciones. El
                         dataset lo quita de Tests y de esa lista; no lo pasa
                         a la otra, que seria cambiar un dato dudoso por otro.
  nondeterministic.csv   se completa con los mutantes sin resultado firme que
                         descubren esas otras pasadas: KILLED sin ningun test
                         que lo mate siempre, o SURVIVED con algun par
                         inestable. El dataset no los incluye.

covMap, killMap, kill.csv y mutants.log no cambian: siguen siendo lo que se
ejecuto. Sin --write solo informa.
"""

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

from .major_format import read_cov_map, read_kill_map

Pair = Tuple[int, int]                   # (test, mutante)
Run = Tuple[str, float]                  # (veredicto, segundos; -1 sin medir)

PAIR_FIELDS = ["Project", "Version", "MutantNo", "TestNo", "List", "Runs", "OtherRuns"]


def is_mixed(runs: Sequence[Run]) -> bool:
    return len({v == "PASS" for v, _ in runs}) == 2


def rejudge_runs(raw: Path) -> Dict[Pair, List[Run]]:
    path = raw / "rejudge.csv"
    if not path.is_file():
        return {}
    out = {}
    with open(path, encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            runs = [x.partition("@") for x in r["Runs"].split()]
            out[int(r["TestNo"]), int(r["MutantNo"])] = [(v, float(s)) for v, _, s in runs]
    return out


def load_runs(specs: Sequence[str]) -> Dict[Pair, List[Tuple[str, List[Run]]]]:
    """{par: [(etiqueta, ejecuciones)]} de ficheros `etiqueta=ruta`."""
    out: Dict[Pair, List[Tuple[str, List[Run]]]] = defaultdict(list)
    for spec in specs:
        label, _, path = spec.partition("=")
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            rec = json.loads(line)
            for t, runs in rec.get("tests", {}).items():
                out[int(t), int(rec["mutant"])].append(
                    (label, [(v, float(s)) for v, s in runs]))
    return out


def drop_short_timeouts(base: List[Run], other: List[Run]) -> List[Run]:
    """Quita de `other` los TIME cortados antes de lo que tarda el test en
    pasar: un TIME a los 60 s de un test que pasa en 100 s es un limite corto,
    no un resultado distinto."""
    passes = [s for v, s in base + other if v == "PASS" and s >= 0]
    if not passes:
        return other
    return [(v, s) for v, s in other if v != "TIME" or s < 0 or s >= min(passes)]


def find_unstable(raw: Path, others: Dict[Pair, List[Tuple[str, List[Run]]]]):
    """(filas de unstable_pairs.csv, {mutante nuevo no determinista: ejecuciones},
    los de ellos que el raw da por KILLED)."""
    cov = set(read_cov_map(raw / "covMap.csv"))
    kills = {(t, m) for t, m, _ in read_kill_map(raw / "killMap.csv")}
    base = rejudge_runs(raw)
    meta = json.loads((raw / "meta.json").read_text(encoding="utf-8"))
    rows, unstable = [], set()
    for pair in sorted(set(base) | set(others), key=lambda p: (p[1], p[0])):
        if pair not in cov:              # test o mutante ya excluidos del raw
            continue
        first = base.get(pair, [])
        extra = [(lab, drop_short_timeouts(first, runs)) for lab, runs in others.get(pair, [])]
        extra = [(lab, runs) for lab, runs in extra if runs]
        if not is_mixed(first + [r for _, runs in extra for r in runs]):
            continue
        unstable.add(pair)
        rows.append({"Project": meta.get("project", ""), "Version": meta.get("version", ""),
                     "MutantNo": pair[1], "TestNo": pair[0],
                     "List": "KillingTests" if pair in kills else "PassingTests",
                     "Runs": _text(first),
                     "OtherRuns": "; ".join(f"{lab}: {_text(runs)}" for lab, runs in extra)})
    by_mutant: Dict[int, List[int]] = defaultdict(list)
    for t, m in unstable:
        by_mutant[m].append(t)
    killers: Dict[int, List[int]] = defaultdict(list)
    for t, m in kills:
        killers[m].append(t)
    known = nondeterministic_mutants(raw)
    text = {(int(r["TestNo"]), int(r["MutantNo"])): " ".join(
        x for x in (r["Runs"], r["OtherRuns"]) if x) for r in rows}
    new = {}
    for m, ts in sorted(by_mutant.items()):
        firm = [t for t in killers[m] if (t, m) not in unstable]
        if m not in known and not firm:
            new[m] = "; ".join(f"{t}: {text[t, m]}" for t in sorted(ts))
    return rows, new, {m for m in new if killers[m]}


def _text(runs: Sequence[Run]) -> str:
    return " ".join(v if s < 0 else f"{v}@{s:g}" for v, s in runs)


def nondeterministic_mutants(raw: Path) -> set:
    path = raw / "nondeterministic.csv"
    if not path.is_file():
        return set()
    with open(path, encoding="utf-8", newline="") as fh:
        return {int(r["MutantNo"]) for r in csv.DictReader(fh)}


def unstable_pairs(raw: Path) -> set:
    path = raw / "unstable_pairs.csv"
    if not path.is_file():
        return set()
    with open(path, encoding="utf-8", newline="") as fh:
        return {(int(r["TestNo"]), int(r["MutantNo"])) for r in csv.DictReader(fh)}


def _write(path: Path, fields: Sequence[str], rows: List[dict]) -> None:
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def register(raw: Path, others: Dict[Pair, List[Tuple[str, List[Run]]]],
             write: bool, tool_commit: str = "") -> dict:
    rows, new, new_killed = find_unstable(raw, others)
    path = raw / "nondeterministic.csv"
    known: List[dict] = []
    if path.is_file():
        with open(path, encoding="utf-8", newline="") as fh:
            known = list(csv.DictReader(fh))
    nondet = known + [{"MutantNo": m, "Status": "KILLED" if m in new_killed else "SURVIVED",
                       "Runs": runs} for m, runs in new.items()]
    nondet.sort(key=lambda r: int(r["MutantNo"]))
    status = Counter(r["Status"] for r in nondet)
    lists = Counter(r["List"] for r in rows)
    fix = {"fix": "resultados_inestables_fuera_del_dataset",
           "mutantes_excluidos": {s: status[s] for s in ("KILLED", "SURVIVED")},
           "mutantes_excluidos_de_otras_pasadas": sorted(new),
           "pares_excluidos": {s: lists[s] for s in ("KillingTests", "PassingTests")},
           "pares_solo_vistos_en_otras_pasadas": sum(
               1 for r in rows if not is_mixed([(x.partition("@")[0], 0)
                                                for x in r["Runs"].split()])),
           "tool_commit": tool_commit}
    if not write:
        return fix
    _write(raw / "unstable_pairs.csv", PAIR_FIELDS, rows)
    if nondet or path.is_file():
        _write(path, ["MutantNo", "Status", "Runs"], nondet)
    meta_path = raw / "meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta["post_fixes"] = [f for f in meta.get("post_fixes", [])
                          if f.get("fix") != fix["fix"]] + [fix]
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n",
                         encoding="utf-8", newline="\n")
    return fix


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--raw", required=True, type=Path)
    ap.add_argument("--runs", nargs="*", default=[], help="etiqueta=fichero.jsonl")
    ap.add_argument("--tool-commit", default="")
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args(argv)
    print(json.dumps(register(args.raw, load_runs(args.runs), args.write, args.tool_commit),
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
