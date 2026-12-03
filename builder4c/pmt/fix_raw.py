"""Correcciones de un raw ya generado que no exigen repetir la mutacion.

  python3 -m pmt.fix_raw --raw <P>_<v>/raw --src-root <repo o source_snapshot> [--write]

Sin --write solo informa. Dos correcciones, cada una solo si hace falta:

  metodos  recalcula el metodo de cada mutante de mutants.log con el
           extractor actual (misma regla que cpp_mutator: la primera funcion
           cuyo cuerpo contiene la linea). Asi se aplican a un raw antiguo
           las mejoras del extractor (p. ej. los argumentos de una
           especializacion de plantilla en el calificador).
  tests    un nombre de test repetido en testMap (dos TEST_F con el mismo
           nombre completo en un binario gtest, que GTEST_FILTER ejecuta
           siempre juntos) es un solo test: se queda la primera aparicion,
           sus filas de covMap/killMap se fusionan sin duplicados y los
           TestNo se renumeran seguidos (testMap, covMap, killMap,
           test_sources.csv, test_timeouts.csv), igual que si la expansion
           ya los hubiera unificado.

Cada correccion aplicada queda anotada en meta.json (`post_fixes`).
Despues hay que regenerar el CSV con pmt.build_dataset y verificarlo con
pmt.verify_dataset.
"""

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Dict, List, Tuple

from .major_format import (read_cov_map, read_kill_map, read_mutants_log,
                           read_test_map, write_cov_map, write_kill_map,
                           write_mutants_log, write_test_map)
from .source_extract import find_functions


def _class_name_for(path: str) -> str:
    return ".".join(Path(path).with_suffix("").parts)


def fix_methods(raw: Path, src_root: Path, write: bool) -> Counter:
    """{(clase, metodo_viejo, metodo_nuevo): n} de los mutantes que cambian."""
    meta = json.loads((raw / "meta.json").read_text(encoding="utf-8"))
    file_by_class = {_class_name_for(s): s for s in meta.get("sources", [])}
    muts = read_mutants_log(raw / "mutants.log")
    funcs_by_file: Dict[str, list] = {}
    changed: Counter = Counter()
    for rec in muts.values():
        rel = file_by_class.get(rec.class_name)
        if rel is None:
            raise SystemExit(f"{raw}: clase {rec.class_name} fuera de meta.sources")
        if rel not in funcs_by_file:
            path = src_root / rel
            if not path.is_file():
                raise SystemExit(f"{raw}: no existe {path}")
            funcs_by_file[rel] = find_functions(
                path.read_text(encoding="utf-8", errors="replace"))
        fn = next((f for f in funcs_by_file[rel]
                   if f.open_brace_line <= rec.line <= f.close_brace_line), None)
        if fn is None:
            raise SystemExit(f"{raw}: mutante {rec.mutant_no} ({rel}:{rec.line}) "
                             "fuera de toda funcion")
        if fn.qualified_signature != rec.method:
            changed[(rec.class_name, rec.method, fn.qualified_signature)] += 1
            rec.method = fn.qualified_signature
    if write and changed:
        write_mutants_log(raw / "mutants.log", [muts[k] for k in sorted(muts)])
    return changed


def _rewrite_test_no_csv(path: Path, final: Dict[int, int]) -> None:
    """Renumera la columna TestNo de un CSV por test (una fila por TestNo
    nuevo: la del primer TestNo viejo que llega a el)."""
    if not path.is_file():
        return
    with open(path, encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        fields = reader.fieldnames or []
        rows = list(reader)
    out: Dict[int, dict] = {}
    for row in rows:
        new = final[int(row["TestNo"])]
        if new not in out:
            row["TestNo"] = str(new)
            out[new] = row
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        for new in sorted(out):
            w.writerow(out[new])


def fix_repeated_tests(raw: Path, write: bool) -> Dict[str, int]:
    """Fusiona los tests de nombre repetido; {} si no hay ninguno."""
    tm = read_test_map(raw / "testMap.csv")
    first: Dict[str, int] = {}
    kept: List[int] = []
    for no in sorted(tm):
        if tm[no] not in first:
            first[tm[no]] = no
            kept.append(no)
    if len(kept) == len(tm):
        return {}
    new_no = {old: i + 1 for i, old in enumerate(kept)}
    final = {old: new_no[first[tm[old]]] for old in tm}

    cov_old = read_cov_map(raw / "covMap.csv")
    cov = sorted({(final[t], m) for t, m in cov_old})
    kill_by: Dict[Tuple[int, int], str] = {}
    conflicts = 0
    for t, m, how in sorted(read_kill_map(raw / "killMap.csv")):
        key = (final[t], m)
        if key in kill_by:
            conflicts += kill_by[key] != how
            continue
        kill_by[key] = how
    stats = {"tests_repetidos": len(tm) - len(kept),
             "filas_covMap_quitadas": len(cov_old) - len(cov),
             "filas_killMap_quitadas": sum(1 for _ in read_kill_map(raw / "killMap.csv"))
                                       - len(kill_by),
             "veredictos_distintos": conflicts}
    if write:
        write_test_map(raw / "testMap.csv", {new_no[o]: tm[o] for o in kept})
        write_cov_map(raw / "covMap.csv", cov)
        write_kill_map(raw / "killMap.csv",
                       [(t, m, how) for (t, m), how in sorted(kill_by.items())])
        _rewrite_test_no_csv(raw / "test_sources.csv", final)
        _rewrite_test_no_csv(raw / "test_timeouts.csv", final)
    return stats


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    ap.add_argument("--raw", required=True, type=Path)
    ap.add_argument("--src-root", required=True, type=Path)
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--tool-commit", default="",
                    help="commit de la herramienta que hace la correccion (meta.json)")
    args = ap.parse_args(argv)

    changed = fix_methods(args.raw, args.src_root, args.write)
    n = sum(changed.values())
    print(f"{args.raw}: {n} mutantes con metodo nuevo en {len(changed)} metodos")
    for (cls, old, new), k in sorted(changed.items()):
        print(f"   {k:4d}  {cls}: {old}  ->  {new}")
    stats = fix_repeated_tests(args.raw, args.write)
    if stats:
        print(f"{args.raw}: tests repetidos fusionados: {stats}")

    fixes = []
    if n:
        fixes.append({"fix": "metodos", "mutantes": n, "metodos": len(changed)})
    if stats:
        fixes.append({"fix": "tests_repetidos", **stats})
    if args.write and fixes:
        meta_path = args.raw / "meta.json"
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        if stats:
            meta["tests"] = meta.get("tests", 0) - stats["tests_repetidos"]
        for f in fixes:
            f["tool_commit"] = args.tool_commit
        meta.setdefault("post_fixes", []).extend(fixes)
        meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n",
                             encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
