"""Aplica a un raw los tests excluidos por inestables y los kills reejecutados
con pmt.rejudge.

  python3 -m pmt.apply_rejudge --raw <P>_<v>/raw --limit 60 --select all \\
      [--exclude excluidos.csv] [--results r0.jsonl r1.jsonl] \\
      [--replace s0.jsonl] [--confirm c0.jsonl c1.jsonl --confirm-limit 180] \\
      [--tool-commit abc1234] [--write]

Sin --write solo informa.

  tests excluidos  (CSV con columnas TestName,Reason; TestName es el id de
      ctest, `<ctest>/<caso>`) desaparecen de testMap, covMap, killMap,
      test_sources y test_timeouts, como si la suite no los tuviera. Un
      mutante que solo cubrian ellos se quita del dataset.
  kills            un par (test, mutante) sigue siendo un kill si no pasa en
      la mayoria de sus ejecuciones, con el veredicto nuevo mas repetido; si
      pasa, se quita. kill.csv y summary.csv se recalculan.
  sustitucion      (--replace) una pasada repetida tras corregir el entorno
      de ejecucion: sus ejecuciones sustituyen a las de --results del mismo
      par, en lugar de sumarse a ellas.
  confirmacion     (--confirm) otra pasada, con un limite mayor, de los
      mutantes que solo mueren por TIME. Si el test tampoco pasa, el kill
      queda confirmado y conserva su veredicto; si pasa, el kill se quita.
  limites          test_timeouts.csv: LimitSeconds pasa a ser al menos --limit,
      el que da los veredictos que quedan, y al menos --confirm-limit en los
      tests que pierden algun kill en la confirmacion (necesitan ese tiempo
      para pasar).

  no deterministas un mutante cuyo estado depende de la ejecucion va a
      nondeterministic.csv: KILLED sin ningun test que falle en todas sus
      repeticiones, o SURVIVED con algun test que fallo en alguna. Su Status
      es el de la mayoria de las repeticiones.

Si un mutante KILLED solo conserva kills ejecutados una vez (el que se repitio
era de un test excluido despues), falta confirmarlo: --pending F escribe esos
MutantNo para pasarlos a `pmt.rejudge time --mutants F`; con --write es un
error que quede alguno.

TestNo y MutantNo no se renumeran: las filas que quedan se pueden comparar con
las de la generacion anterior. Cada par reejecutado queda en rejudge.csv y el
resumen en meta.json (`post_fixes`). Despues hay que regenerar los CSV con
pmt.build_dataset y verificarlos con pmt.verify_dataset.
"""

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

from .major_format import (read_cov_map, read_kill_map, read_mutants_log,
                           read_test_map, write_cov_map, write_kill_csv,
                           write_kill_map, write_mutants_log,
                           write_summary_csv, write_test_map)
from .rejudge import select_pairs
from .verify_dataset import raw_id

Pair = Tuple[int, int]                    # (test, mutante)


def decide(runs: Sequence[Sequence]) -> str:
    """Veredicto de un par a partir de sus ejecuciones [(veredicto, s)]."""
    bad = [v for v, _ in runs if v != "PASS"]
    if 2 * len(bad) <= len(runs):
        return "PASS"
    return Counter(bad).most_common(1)[0][0]


def stability_of(status: str, kills: Dict[int, List], passed: Dict[int, List]) -> str:
    """"" si el estado del mutante es firme, "pendiente" si falta repetir su
    kill o "no_determinista". kills/passed: {test: ejecuciones} de los pares
    que quedan como kill y de los que dejan de serlo (ejecuciones vacias: par
    no reejecutado, vale el veredicto confirmado de la generacion)."""
    if status == "LIVE":
        return "no_determinista" if any(v != "PASS" for r in passed.values() for v, _ in r) else ""
    if any(not r or (len(r) > 1 and all(v != "PASS" for v, _ in r)) for r in kills.values()):
        return ""
    return "pendiente" if any(len(r) == 1 for r in kills.values()) else "no_determinista"


def merge_confirm(results: Dict[Pair, List], confirm: Dict[Pair, List]) -> Dict[Pair, List]:
    """Ejecuciones de cada par con las de la confirmacion. Un par que pasa con
    el limite mayor, o que se repitio entero con el, se juzga solo por esas
    ejecuciones; si no, la de confirmacion se suma a las anteriores."""
    out = dict(results)
    for pair, runs in confirm.items():
        alone = len(runs) > 1 or decide(runs) == "PASS"
        out[pair] = list(runs) if alone else list(out.get(pair, [])) + list(runs)
    return out


def load_results(paths: Iterable[Path]) -> Dict[Pair, List]:
    """Ejecuciones de cada par en todos los ficheros. Si un par aparece en
    varios (un mutante repetido en dos tandas), cuentan todas sus
    ejecuciones: quedarse con la ultima escondería un resultado distinto."""
    out: Dict[Pair, List] = {}
    for path in paths:
        for line in path.read_text(encoding="utf-8").splitlines():
            rec = json.loads(line)
            if "error" in rec:
                raise SystemExit(f"{path}: mutante {rec['mutant']}: {rec['error']}")
            for t, runs in rec["tests"].items():
                out.setdefault((int(t), rec["mutant"]), []).extend(runs)
    return out


def replace_results(results: Dict[Pair, List], newer: Dict[Pair, List]) -> Dict[Pair, List]:
    """Los pares de `newer` se juzgan solo por sus ejecuciones."""
    out = dict(results)
    out.update({pair: list(runs) for pair, runs in newer.items()})
    return out


def _read_rows(path: Path) -> Tuple[List[str], List[Dict[str, str]]]:
    with open(path, encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        return list(reader.fieldnames or []), list(reader)


def _write_rows(path: Path, fields: Sequence[str], rows: Iterable[dict]) -> None:
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def apply(raw: Path, exclude: Dict[str, str], results: Dict[Pair, List], select: str,
          limit_s: int, write: bool, tool_commit: str = "",
          pending_out: Optional[Path] = None, confirm: Optional[Dict[Pair, List]] = None,
          confirm_limit_s: int = 0) -> dict:
    tests = read_test_map(raw / "testMap.csv")
    gone: Set[int] = {no for no, name in tests.items() if raw_id(name) in exclude}
    cov = [(t, m) for t, m in read_cov_map(raw / "covMap.csv") if t not in gone]
    old_kills = read_kill_map(raw / "killMap.csv")
    kills = [k for k in old_kills if k[0] not in gone]

    # todo par pedido tiene que estar reejecutado: si falta alguno, la matriz
    # mezclaria veredictos de dos condiciones distintas
    if results:
        wanted = {(t, m) for m, ts in select_pairs(old_kills, select, gone).items() for t in ts}
        missing = wanted - set(results)
        if missing:
            raise SystemExit(f"{raw}: faltan {len(missing)} pares por reejecutar, "
                             f"p. ej. {sorted(missing)[:3]}")
    confirm = {k: r for k, r in (confirm or {}).items() if k[0] not in gone}
    results = merge_confirm(results, confirm)
    slow_tests = {t for (t, _), r in confirm.items() if decide(r) == "PASS"}
    changes: Counter = Counter()
    new_kills, log_rows, mixed = [], [], 0
    runs_kill: Dict[int, Dict[int, List]] = defaultdict(dict)
    runs_pass: Dict[int, Dict[int, List]] = defaultdict(dict)
    for t, m, v in kills:
        runs = results.get((t, m))
        new = decide(runs) if runs else v
        if runs:
            mixed += len({r[0] == "PASS" for r in runs}) == 2
            changes[f"{v}->{new}"] += 1
            log_rows.append({"TestNo": t, "MutantNo": m, "Before": v, "After": new,
                             "Runs": " ".join(f"{a}@{s}" for a, s in runs)})
        (runs_pass if new == "PASS" else runs_kill)[m][t] = runs or []
        if new != "PASS":
            new_kills.append((t, m, new))

    muts = read_mutants_log(raw / "mutants.log")
    covered = {m for _, m in cov}
    dropped = sorted(set(muts) - covered)
    _, old_status_rows = _read_rows(raw / "kill.csv")
    status_col = [c for c in old_status_rows[0] if c != "MutantNo"][0]
    old_status = {int(r["MutantNo"]): r[status_col] for r in old_status_rows}
    first: Dict[int, str] = {}
    for t, m, v in sorted(new_kills):
        first.setdefault(m, v)
    status = {m: first.get(m, "LIVE") for m in sorted(muts) if m in covered}
    killed_without = {m for _, m, _ in kills}           # solo con la exclusion
    unstable = {m: stability_of(s, runs_kill[m], runs_pass[m]) for m, s in status.items()}
    pending = sorted(m for m, u in unstable.items() if u == "pendiente")
    nondet = sorted(m for m, u in unstable.items() if u == "no_determinista")
    if pending_out:
        pending_out.write_text("".join(f"{m}\n" for m in pending), encoding="utf-8")
    to_live = {m for m, s in status.items() if s == "LIVE" and old_status[m] != "LIVE"}
    by_exclusion = {m for m in to_live if m not in killed_without}

    fix = {
        "fix": "fiabilidad_de_kills",
        "tests_excluidos": [{"test": raw_id(tests[t]), "motivo": exclude[raw_id(tests[t])]}
                            for t in sorted(gone)],
        "kills_de_tests_excluidos": len(old_kills) - len(kills),
        "mutantes_sin_cobertura_quitados": dropped,
        "kills_reejecutados": len(log_rows), "seleccion": select if results else None,
        "limite_minimo_s": limit_s, "cambios_de_veredicto": dict(sorted(changes.items())),
        "confirmacion": {"limite_s": confirm_limit_s,
                         "mutantes": len({m for _, m in confirm}),
                         "kills_quitados": sum(1 for r in confirm.values() if decide(r) == "PASS"),
                         "mutantes_a_SURVIVED": sorted(
                             to_live & {m for _, m in confirm})} if confirm else None,
        "pares_no_unanimes": mixed,
        "mutantes_no_deterministas": {
            s: sum(1 for m in nondet if (status[m] == "LIVE") == (s == "SURVIVED"))
            for s in ("KILLED", "SURVIVED")},
        "mutantes_por_confirmar": len(pending),
        "mutantes_a_SURVIVED": len(to_live),
        "mutantes_a_SURVIVED_por_exclusion": len(by_exclusion),
        "tool_commit": tool_commit,
    }
    if not write:
        return fix
    if pending:
        raise SystemExit(f"{raw}: {len(pending)} mutantes por confirmar (--pending)")
    del fix["mutantes_por_confirmar"]

    write_test_map(raw / "testMap.csv", {n: s for n, s in sorted(tests.items()) if n not in gone})
    write_cov_map(raw / "covMap.csv", sorted(cov))
    write_kill_map(raw / "killMap.csv", sorted(new_kills))
    write_kill_csv(raw / "kill.csv", status)
    write_mutants_log(raw / "mutants.log", [muts[m] for m in sorted(muts) if m in covered])
    for name, key, keep in (("mutant_locations.csv", "MutantNo", lambda n: n in covered),
                            ("test_sources.csv", "TestNo", lambda n: n not in gone),
                            ("test_timeouts.csv", "TestNo", lambda n: n not in gone)):
        fields, rows = _read_rows(raw / name)
        rows = [r for r in rows if keep(int(r[key]))]
        if name == "test_timeouts.csv" and results:
            for r in rows:
                r["LimitSeconds"] = str(max(int(r["LimitSeconds"]), limit_s,
                                            confirm_limit_s if int(r["TestNo"]) in slow_tests else 0))
        _write_rows(raw / name, fields, rows)
    if log_rows:
        _write_rows(raw / "rejudge.csv", ["TestNo", "MutantNo", "Before", "After", "Runs"],
                    log_rows)
        _write_rows(raw / "nondeterministic.csv", ["MutantNo", "Status", "Runs"],
                    [{"MutantNo": m, "Status": "SURVIVED" if status[m] == "LIVE" else "KILLED",
                      "Runs": "; ".join(f"{t}: {' '.join(v for v, _ in r)}" for t, r in sorted(
                          {**runs_kill[m], **runs_pass[m]}.items()))} for m in nondet])
    _, srows = _read_rows(raw / "summary.csv")
    killed = sum(1 for s in status.values() if s != "LIVE")
    write_summary_csv(raw / "summary.csv", len(status), len(status), killed,
                      len(status) - killed, float(srows[0]["RuntimePreprocSeconds"]),
                      float(srows[0]["RuntimeAnalysisSeconds"]))
    meta_path = raw / "meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta["tests"] = len(tests) - len(gone)
    meta.setdefault("post_fixes", []).append(fix)
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return fix


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    ap.add_argument("--raw", required=True, type=Path)
    ap.add_argument("--exclude", type=Path)
    ap.add_argument("--results", type=Path, nargs="*", default=[])
    ap.add_argument("--replace", type=Path, nargs="*", default=[],
                    help="pasada que sustituye a --results en sus pares")
    ap.add_argument("--select", choices=("only-time", "any-time", "all"), default="any-time")
    ap.add_argument("--limit", type=int, default=60)
    ap.add_argument("--confirm", type=Path, nargs="*", default=[])
    ap.add_argument("--confirm-limit", type=int, default=0)
    ap.add_argument("--tool-commit", default="")
    ap.add_argument("--pending", type=Path, help="escribe los MutantNo por confirmar")
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args(argv)
    exclude = {}
    if args.exclude:
        exclude = {r["TestName"]: r["Reason"] for r in _read_rows(args.exclude)[1]}
    results = replace_results(load_results(args.results), load_results(args.replace))
    fix = apply(args.raw, exclude, results, args.select, args.limit,
                args.write, args.tool_commit, args.pending,
                load_results(args.confirm), args.confirm_limit)
    print(args.raw, json.dumps(fix, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
