"""Monta el dataset publicable a partir de las salidas del batch.

  python3 -m pmt.publish_dataset --dest ../dataset \
      --run out_run3_aws --run out_run3_ly --run out_run3_catch \
      --work /pmt_work [--legacy-name legacy_2026-09-09]

Hace:
  1. si `dest` ya tiene contenido, lo mueve a `dest/<legacy-name>/` (no borra)
  2. copia cada `<run>/<P>_<v>/` a `dest/projects/<P>_<v>/`
  3. `dest/projects/<P>_<v>/source_snapshot/`: copia, desde el checkout del
     batch (`<work>/<proyecto>[@<v>]/repo`, que esta en el commit de esa
     version), los ficheros fuente mutados y los ficheros de test enlazados
     en `<P>_<v>_test_sources.csv`, con su ruta relativa al repo
  4. concatena los CSV (pmt.merge_datasets) en `dest/`
  5. une los report.json de cada run en `dest/report.json` / `report.md`

Se ejecuta dentro del contenedor (necesita `<work>`); sin `--work` omite el
paso 3.
"""

import argparse
import csv
import json
import shutil
import sys
from pathlib import Path

from .merge_datasets import _natural, dataset_dirs, merge

csv.field_size_limit(1 << 30)


def snapshot(pdir: Path, repo: Path) -> int:
    prefix = pdir.name
    meta = json.loads((pdir / f"{prefix}_meta.json").read_text(encoding="utf-8"))
    files = set(meta.get("sources", []))
    ts = pdir / f"{prefix}_test_sources.csv"
    if ts.is_file():
        with open(ts, encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh):
                if row.get("TestFile"):
                    files.add(row["TestFile"])
    out = pdir / "source_snapshot"
    n = 0
    for rel in sorted(files):
        src = repo / rel
        if not src.is_file() or Path(rel).is_absolute() or ".." in Path(rel).parts:
            continue
        dst = out / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        n += 1
    (out / "COMMIT").write_text(
        f"{meta.get('repo_url', '')} @ {meta.get('commit', '')}\n", encoding="utf-8")
    return n


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dest", required=True)
    ap.add_argument("--run", action="append", required=True)
    ap.add_argument("--work", default="")
    ap.add_argument("--legacy-name", default="legacy")
    args = ap.parse_args(argv)

    dest = Path(args.dest)
    dest.mkdir(parents=True, exist_ok=True)
    legacy = dest / args.legacy_name
    existing = [p for p in dest.iterdir() if not p.name.startswith("legacy")]
    if existing and not legacy.exists():
        # primera publicacion sobre un dataset anterior: se aparta entero
        legacy.mkdir()
        for p in existing:
            shutil.move(str(p), str(legacy / p.name))
        print(f"contenido anterior movido a {legacy}")
    elif existing:
        # republicacion: el legacy ya existe y no se toca; los ficheros
        # generados se sustituyen y el resto (README, verificacion) se conserva
        for name in ("projects", "pmt_dataset_results.csv", "pmt_dataset_test_map.csv",
                     "pmt_dataset_test_sources.csv", "pmt_dataset_meta.json",
                     "report.json", "report.md"):
            target = dest / name
            if target.is_dir():
                shutil.rmtree(target)
            elif target.exists():
                target.unlink()
    projects = dest / "projects"
    projects.mkdir(exist_ok=True)

    reports = []
    for run in args.run:
        run = Path(run)
        for pdir, _, _ in dataset_dirs(run):
            target = projects / pdir.name
            if target.exists():
                shutil.rmtree(target)
            shutil.copytree(pdir, target,
                            ignore=shutil.ignore_patterns("mutation.log"))
            # salida del batch: <P>_<v>/mutation.log; version ya publicada
            # (se republica junto a otras): ya esta en raw/
            log = pdir / "mutation.log"
            if not log.is_file():
                log = pdir / "raw" / "mutation.log"
            if log.is_file():
                shutil.copy2(log, target / "raw" / "mutation.log")
            if args.work:
                meta = json.loads((target / f"{pdir.name}_meta.json").read_text(encoding="utf-8"))
                work_dir = meta.get("work_dir") or meta.get("project_dir", "")
                repo = Path(args.work) / work_dir / "repo"
                if repo.is_dir():
                    print(f"{pdir.name}: {snapshot(target, repo)} ficheros en source_snapshot/")
        rj = run / "report.json"
        if rj.is_file():
            reports.extend(json.loads(rj.read_text(encoding="utf-8")))

    # una misma version puede aparecer en varios runs (p. ej. un intento
    # fallido y su relanzamiento): se queda la entrada OK, o la ultima
    by_key = {}
    for r in reports:
        key = (r["project"], str(r.get("version", "1")))
        prev = by_key.get(key)
        if prev is None or r.get("ok") or not prev.get("ok"):
            by_key[key] = r
    reports = [by_key[k] for k in sorted(by_key, key=lambda k: (k[0].lower(), _natural(k[1])))]
    # el numero de tests es el del meta.json publicado: refleja las
    # correcciones hechas despues del batch (pmt.fix_raw fusiona tests repetidos)
    for r in reports:
        short = r["project"].split("___")[-1]
        name = f"{short}_{r.get('version', '1')}"
        meta_path = projects / name / f"{name}_meta.json"
        if meta_path.is_file():
            r["tests"] = json.loads(meta_path.read_text(encoding="utf-8")).get("tests", r["tests"])

    rc = merge(projects)
    for name in ("pmt_dataset_results.csv", "pmt_dataset_test_map.csv",
                 "pmt_dataset_test_sources.csv", "pmt_dataset_meta.json"):
        if (projects / name).is_file():
            shutil.move(str(projects / name), str(dest / name))

    (dest / "report.json").write_text(json.dumps(reports, indent=2, ensure_ascii=False) + "\n",
                                      encoding="utf-8")
    lines = ["# Reporte batch PMT", "",
             "| Proyecto | Version | Estado | Commit | Tests | Mutantes | Cubiertos | Muertos "
             "| Vivos | Filas | Horas |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in reports:
        lines.append(f"| {r['project']} | {r.get('version', '1')} | "
                     f"{'OK' if r.get('ok') else 'FALLO'} | "
                     f"{(r.get('commit') or '')[:10]} | {r['tests']} | {r['mutants']} | "
                     f"{r['covered']} | {r['killed']} | {r['live']} | {r['rows']} | "
                     f"{r.get('seconds', 0) / 3600:.1f} |")
    (dest / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return rc


if __name__ == "__main__":
    sys.exit(main())
