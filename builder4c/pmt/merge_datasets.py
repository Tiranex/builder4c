"""Concatena los datasets por proyecto y version del batch en un unico dataset.

Recorre <out>/<Proyecto>_<version>/<Proyecto>_<version>_results.csv (y
_test_map.csv, _test_sources.csv, _meta.json) y escribe:

  pmt_dataset_results.csv       Project, Version + las 19 columnas
  pmt_dataset_test_map.csv      Project, Version, TestMethod, TestMethodCode
  pmt_dataset_test_sources.csv  Project, Version + columnas de test_sources
  pmt_dataset_meta.json         {"<Proyecto>_<version>": meta}

Los ficheros por version (<P>_<v>_results.csv...) mantienen el esquema exacto
del dataset Java; los concatenados anteponen Project y Version porque, con
varias versiones de un proyecto, la misma Class/Count o el mismo TestMethod
aparece en todas ellas.

Uso (desde builder4c/):
  python3 -m pmt.merge_datasets --out out_batch_docker
"""

import argparse
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import List, Tuple

csv.field_size_limit(1 << 30)

KEY_COLUMNS = ["Project", "Version"]


def _natural(text: str):
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", text)]


def dataset_dirs(out_root: Path) -> List[Tuple[Path, str, str]]:
    """(directorio, proyecto, version) de cada <P>_<v>/ con su _results.csv,
    ordenados por proyecto y version. Proyecto y version salen de meta.json
    si existe; si no, del nombre del directorio (ultimo `_`)."""
    found = []
    for d in out_root.iterdir():
        if not d.is_dir() or not (d / f"{d.name}_results.csv").is_file():
            continue
        project, _, version = d.name.rpartition("_")
        meta_path = d / f"{d.name}_meta.json"
        if meta_path.is_file():
            try:
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
                project = meta.get("project") or project
                version = str(meta.get("version") or version)
            except json.JSONDecodeError:
                pass
        if not project:
            continue
        found.append((d, project, version))
    found.sort(key=lambda t: (t[1].lower(), _natural(t[2])))
    return found


def _concat(dirs, suffix: str, out_path: Path, header_override=None):
    """Concatena <dir>/<dir>_<suffix> anteponiendo Project y Version.
    Devuelve (cabecera, filas) o (None, []) si ningun directorio lo tiene."""
    header = None
    rows = []
    for d, project, version in dirs:
        path = d / f"{d.name}_{suffix}"
        if not path.is_file():
            continue
        with open(path, encoding="utf-8", newline="") as fh:
            reader = csv.reader(fh)
            head = next(reader, None)
            if head is None:
                continue
            if header is None:
                header = head
            elif head != header:
                raise ValueError(f"cabecera distinta en {path}")
            rows.extend([project, version] + row for row in reader)
    if header is None:
        return None, []
    header = header_override or header
    with open(out_path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(KEY_COLUMNS + header)
        w.writerows(rows)
    return header, rows


def merge(out_root: Path) -> int:
    dirs = dataset_dirs(out_root)
    if not dirs:
        print("no hay <P>_<v>/<P>_<v>_results.csv en", out_root, file=sys.stderr)
        return 1
    try:
        header, rows = _concat(dirs, "results.csv", out_root / "pmt_dataset_results.csv")
        _, tm_rows = _concat(dirs, "test_map.csv", out_root / "pmt_dataset_test_map.csv",
                             header_override=["TestMethod", "TestMethodCode"])
        ts_header, ts_rows = _concat(dirs, "test_sources.csv",
                                     out_root / "pmt_dataset_test_sources.csv")
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 1
    assert header is not None  # hay al menos un _results.csv

    status_idx = len(KEY_COLUMNS) + header.index("Status")
    per_version = Counter((r[0], r[1]) for r in rows)
    status = Counter(r[status_idx] for r in rows)

    # commit y fuentes mutadas de cada version (meta.json)
    metas = {}
    for d, _, _ in dirs:
        path = d / f"{d.name}_meta.json"
        if path.is_file():
            try:
                metas[d.name] = json.loads(path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                continue
    if metas:
        (out_root / "pmt_dataset_meta.json").write_text(
            json.dumps(metas, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    projects = {p for p, _ in per_version}
    print(f"{len(rows)} filas de mutantes de {len(projects)} proyectos y "
          f"{len(per_version)} versiones -> {out_root / 'pmt_dataset_results.csv'}")
    for d, project, version in dirs:
        commit = (metas.get(d.name) or {}).get("commit", "")
        print(f"  {project:24s} v{version:6s} {per_version[(project, version)]:5d}  "
              f"{commit[:12]}")
    print("Status:", dict(status))
    print(f"{len(tm_rows)} tests -> {out_root / 'pmt_dataset_test_map.csv'}")
    if ts_header:
        file_idx = len(KEY_COLUMNS) + 1
        linked = sum(1 for r in ts_rows if len(r) > file_idx and r[file_idx])
        print(f"{linked}/{len(ts_rows)} tests con enlace a su codigo -> "
              f"{out_root / 'pmt_dataset_test_sources.csv'}")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True,
                        help="directorio de salida del batch")
    args = parser.parse_args(argv)
    return merge(Path(args.out))


if __name__ == "__main__":
    sys.exit(main())
