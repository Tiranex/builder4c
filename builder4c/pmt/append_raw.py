"""Anade a un raw ya generado los mutantes de otra ejecucion de la misma
version (p. ej. operadores nuevos generados con --operators), sin repetir la
mutacion de los que ya habia.

  python3 -m pmt.append_raw --base <P>_<v>/raw --add <otra>/<P>_<v>/raw \\
      --out <nuevo>/<P>_<v>/raw [--allow-test-mismatch]

El resultado de cada mutante no depende del resto, asi que basta con:

  mutantes   los de --add se numeran a continuacion del ultimo de --base
             (mutants.log, mutant_locations.csv, kill.csv, covMap, killMap).
  tests      se mantiene el testMap de --base; los tests de --add se
             traducen por nombre. Si alguno no esta en --base (o un test de
             --base falta en --add, p. ej. rojo en la linea base de esa
             ejecucion) la fusion se detiene, salvo con
             --allow-test-mismatch: entonces se descartan las filas de
             covMap/killMap de los tests sin pareja, el estado del mutante se
             recalcula con los kills que quedan y un mutante que se queda sin
             ningun test que lo cubra se descarta.
  resto      test_sources.csv, ctest_tests.json y test_timeouts.csv son los de
             --base (mismo testMap); summary.csv se recalcula; meta.json es el
             de --base con una entrada en `appended` (operadores, tool_commit,
             candidatos, descartes y tests sin pareja de --add).

Ambos raws deben ser de la misma version (mismo commit) y no compartir
mutantes (operadores disjuntos). Despues hay que regenerar el CSV con
pmt.build_dataset y verificarlo con pmt.verify_dataset.
"""

import argparse
import csv
import json
import shutil
import sys
from pathlib import Path
from typing import Dict, List, Tuple

from .major_format import (read_cov_map, read_kill_map, read_mutants_log,
                           read_test_map, write_cov_map, write_kill_csv,
                           write_kill_map, write_mutants_log, write_summary_csv)

# ficheros de --base que se copian tal cual (dependen solo del testMap)
_COPY_FROM_BASE = ("testMap.csv", "test_sources.csv", "ctest_tests.json",
                   "test_timeouts.csv")


class AppendError(Exception):
    pass


def _read_kill_csv(path: Path) -> Dict[int, str]:
    with open(path, encoding="utf-8", newline="") as fh:
        rows = list(csv.reader(fh))
    return {int(r[0]): r[1] for r in rows[1:] if r}


def _read_locations(path: Path) -> List[List[str]]:
    with open(path, encoding="utf-8", newline="") as fh:
        rows = list(csv.reader(fh))
    return rows[1:]


def _read_summary(path: Path) -> Tuple[float, float]:
    with open(path, encoding="utf-8", newline="") as fh:
        rows = list(csv.reader(fh))
    return float(rows[1][4]), float(rows[1][5])


def append_raw(base: Path, add: Path, out: Path,
               allow_test_mismatch: bool = False) -> dict:
    """Escribe en `out` el raw fusionado; devuelve la entrada de `appended`."""
    base_meta = json.loads((base / "meta.json").read_text(encoding="utf-8"))
    add_meta = json.loads((add / "meta.json").read_text(encoding="utf-8"))
    if base_meta.get("commit") and add_meta.get("commit") \
            and base_meta["commit"] != add_meta["commit"]:
        raise AppendError(f"commits distintos: {base_meta['commit']} != "
                          f"{add_meta['commit']}")
    if sorted(base_meta.get("sources", [])) != sorted(add_meta.get("sources", [])):
        raise AppendError("los ficheros mutados no coinciden")

    # tests: nombre -> TestNo de --base
    base_tests = read_test_map(base / "testMap.csv")
    add_tests = read_test_map(add / "testMap.csv")
    no_by_name = {name: no for no, name in base_tests.items()}
    test_no_map: Dict[int, int] = {no: no_by_name[name] for no, name in add_tests.items()
                                   if name in no_by_name}
    unmapped = sorted(name for name in add_tests.values() if name not in no_by_name)
    missing = sorted(set(base_tests.values()) - set(add_tests.values()))
    if (unmapped or missing) and not allow_test_mismatch:
        raise AppendError(
            f"{len(unmapped)} tests de --add no estan en --base y "
            f"{len(missing)} de --base faltan en --add (p. ej. "
            f"{(unmapped + missing)[:3]}); usar --allow-test-mismatch")

    # mutantes: --add se numera a continuacion de --base
    base_muts = read_mutants_log(base / "mutants.log")
    add_muts = read_mutants_log(add / "mutants.log")
    offset = max(base_muts) if base_muts else 0
    base_locs = _read_locations(base / "mutant_locations.csv")
    add_locs = {int(r[0]): r for r in _read_locations(add / "mutant_locations.csv")}
    seen = {(r[1], r[2], r[3], r[4], base_muts[int(r[0])].operator)
            for r in base_locs if int(r[0]) in base_muts}
    for no, r in add_locs.items():
        if (r[1], r[2], r[3], r[4], add_muts[no].operator) in seen:
            raise AppendError(f"el mutante {no} de --add ya esta en --base "
                              f"({add_muts[no].operator} {r[1]}:{r[2]})")

    add_cov = [(test_no_map[t], m) for t, m in read_cov_map(add / "covMap.csv")
               if t in test_no_map]
    add_kill = [(test_no_map[t], m, v)
                for t, m, v in read_kill_map(add / "killMap.csv")
                if t in test_no_map]
    covered = {m for _, m in add_cov}
    add_status = _read_kill_csv(add / "kill.csv")
    dropped_uncovered = sorted(m for m in add_muts if m not in covered)
    if unmapped or missing:
        # estado recalculado con los kills que quedan (el del test de menor
        # numero, como si la ejecucion hubiera sido sin el test sin pareja)
        first_kill: Dict[int, Tuple[int, str]] = {}
        for t, m, v in add_kill:
            if m not in first_kill or t < first_kill[m][0]:
                first_kill[m] = (t, v)
        for m in add_muts:
            add_status[m] = first_kill[m][1] if m in first_kill else "LIVE"
    keep = [m for m in sorted(add_muts) if m in covered]
    renum = {m: offset + i + 1 for i, m in enumerate(keep)}

    records = [base_muts[m] for m in sorted(base_muts)]
    for m in keep:
        rec = add_muts[m]
        rec.mutant_no = renum[m]
        records.append(rec)
    cov = read_cov_map(base / "covMap.csv") + [(t, renum[m]) for t, m in add_cov
                                               if m in renum]
    kill = read_kill_map(base / "killMap.csv") + [(t, renum[m], v)
                                                  for t, m, v in add_kill if m in renum]
    status = _read_kill_csv(base / "kill.csv")
    status.update({renum[m]: add_status[m] for m in keep})
    locs = base_locs + [[str(renum[m])] + add_locs[m][1:] for m in keep]

    out.mkdir(parents=True, exist_ok=True)
    for name in _COPY_FROM_BASE:
        if (base / name).is_file():
            shutil.copyfile(base / name, out / name)
    write_mutants_log(out / "mutants.log", records)
    cov.sort()
    kill.sort()
    write_cov_map(out / "covMap.csv", cov)
    write_kill_map(out / "killMap.csv", kill)
    write_kill_csv(out / "kill.csv", status)
    with open(out / "mutant_locations.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["MutantNo", "File", "StartOff", "EndOff", "Replacement"])
        w.writerows(locs)
    covered_all = {m for _, m in cov}
    killed_all = {m for _, m, _ in kill}
    pre_b, ana_b = _read_summary(base / "summary.csv")
    pre_a, ana_a = _read_summary(add / "summary.csv")
    write_summary_csv(out / "summary.csv", len(records), len(covered_all),
                      len(killed_all), len(covered_all - killed_all),
                      pre_b + pre_a, ana_b + ana_a)
    for log_name, dest in (("mutation.log", "mutation.log"),):
        if (base / log_name).is_file():
            shutil.copyfile(base / log_name, out / dest)

    entry = {
        "operators": add_meta.get("operators"),
        "tool_commit": add_meta.get("tool_commit"),
        "generated_at": add_meta.get("generated_at"),
        "candidates": add_meta.get("candidates"),
        "discarded_no_compile": add_meta.get("discarded_no_compile"),
        "discarded_budget": add_meta.get("discarded_budget"),
        "partial": bool(add_meta.get("partial")),
        "partial_reason": add_meta.get("partial_reason", ""),
        "mutants": len(keep),
        "first_mutant_no": offset + 1 if keep else None,
        "dropped_uncovered": len(dropped_uncovered),
        "tests_not_in_base": len(unmapped),
        "tests_missing_from_add": len(missing),
    }
    meta = dict(base_meta)
    meta.setdefault("appended", []).append(entry)
    if entry["partial"]:
        meta["partial"] = True
        meta["partial_reason"] = "; ".join(
            x for x in (base_meta.get("partial_reason", ""),
                        f"ampliacion {entry['operators']}: {entry['partial_reason']}") if x)
    (out / "meta.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return entry


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Anade a un raw los mutantes de otra "
                                 "ejecucion de la misma version")
    ap.add_argument("--base", required=True, type=Path)
    ap.add_argument("--add", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--allow-test-mismatch", action="store_true")
    args = ap.parse_args(argv)
    if args.out.resolve() in (args.base.resolve(), args.add.resolve()):
        print("--out debe ser un directorio distinto de --base y --add",
              file=sys.stderr)
        return 2
    try:
        entry = append_raw(args.base, args.add, args.out, args.allow_test_mismatch)
    except AppendError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(entry, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
