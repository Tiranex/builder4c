"""Fusiona las k partes de una version generada con --shard i/k.

  python3 -m pmt.merge_shards --out <P>_<v>/raw <parte1>/raw <parte2>/raw ...

Cada parte es una ejecucion completa (mismo commit, mismos ficheros y tests)
sobre 1 de cada k candidatos. Usa pmt.append_raw para renumerar mutantes y
traducir los tests por nombre, y suma los contadores de meta.json, de modo
que el resultado equivale a una sola ejecucion. Si algun test falta en una
parte (p. ej. rojo en su linea base) la fusion se detiene.

Antes se quitan de todas las partes los tests de `unstable_tests` del
pmt_overrides.json del proyecto: un test inestable puede salir verde en la
linea base de unas partes y rojo en la de otras, y descubrirse con la
generacion ya en marcha. El resultado es el mismo que si se hubiera excluido
desde el principio (pmt.apply_rejudge.apply); lo quitado queda en
`tests_quitados_al_fusionar` de meta.json.
"""

import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Dict, List, Optional

from .append_raw import AppendError, append_raw
from .apply_rejudge import apply as apply_exclusion
from .major_format import read_test_map
from .verify_dataset import raw_id

_SUM = ("candidates", "discarded_no_compile", "discarded_budget")


def unstable_of(projects: Path, project_dir: str) -> Dict[str, str]:
    path = projects / project_dir / "pmt_overrides.json"
    if not project_dir or not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8")).get("unstable_tests") or {}


def merge_shards(parts: List[Path], out: Path,
                 exclude: Optional[Dict[str, str]] = None) -> dict:
    metas = [json.loads((p / "meta.json").read_text(encoding="utf-8")) for p in parts]
    shards = [m.get("shard") for m in metas]
    k = len(parts)
    if sorted(shards, key=str) != sorted((f"{i}/{k}" for i in range(1, k + 1)), key=str):
        raise AppendError(f"faltan o sobran partes: {shards} (se esperaban {k})")
    if len({m.get("tool_commit") for m in metas}) != 1:
        raise AppendError("partes generadas con distinto tool_commit")
    removed: Dict[str, str] = {}
    uncovered = 0
    with tempfile.TemporaryDirectory(dir=str(out.parent)) as tmp:
        clean = []
        for i, part in enumerate(parts, 1):
            names = {raw_id(n) for n in read_test_map(part / "testMap.csv").values()}
            gone = {t: why for t, why in (exclude or {}).items() if t in names}
            if gone:
                copy = Path(tmp) / f"p{i}"
                shutil.copytree(part, copy)
                fix = apply_exclusion(copy, gone, {}, "all", 0, True)
                uncovered += len(fix["mutantes_sin_cobertura_quitados"])
                removed.update(gone)
                part = copy
            clean.append(part)
        meta = _merge(clean, metas, out, Path(tmp))
    if removed:
        meta["tests_quitados_al_fusionar"] = removed
        meta["mutantes_sin_cobertura_quitados"] = uncovered
        _write_meta(out, meta)
    return meta


def _write_meta(out: Path, meta: dict) -> None:
    (out / "meta.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _merge(parts: List[Path], metas: List[dict], out: Path, tmp: Path) -> dict:
    tests = [set(read_test_map(p / "testMap.csv").values()) for p in parts]
    if any(t != tests[0] for t in tests):
        diff = sorted(set.union(*tests) - set.intersection(*tests))
        raise AppendError(f"los tests no coinciden entre partes: {diff[:5]}")
    acc = parts[0]
    for i, part in enumerate(parts[1:], 2):
        nxt = tmp / f"m{i}"
        append_raw(acc, part, nxt)
        acc = nxt
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(acc, out)
    meta = json.loads((out / "meta.json").read_text(encoding="utf-8"))
    meta.pop("appended", None)
    meta.pop("post_fixes", None)
    for key in _SUM:
        meta[key] = sum(int(m.get(key) or 0) for m in metas)
    meta["shard"] = None
    meta["shards"] = len(parts)
    meta["partial"] = any(m.get("partial") for m in metas)
    meta["partial_reason"] = "; ".join(
        f"parte {m['shard']}: {m['partial_reason']}" for m in metas if m.get("partial"))
    _write_meta(out, meta)
    return meta


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Fusiona las partes de --shard i/k")
    ap.add_argument("parts", nargs="+", type=Path, help="raw de cada parte")
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--projects", type=Path, default=Path("projects_v1"),
                    help="de donde leer unstable_tests (defecto: projects_v1)")
    args = ap.parse_args(argv)
    project_dir = json.loads((args.parts[0] / "meta.json").read_text(
        encoding="utf-8")).get("project_dir", "")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    try:
        meta = merge_shards(args.parts, args.out,
                            unstable_of(args.projects, project_dir))
    except AppendError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(json.dumps({key: meta.get(key) for key in
                      (*_SUM, "tests", "shards", "partial")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
