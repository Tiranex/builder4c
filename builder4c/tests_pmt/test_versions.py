"""Varias versiones por proyecto (escenario cross-version): versions.json,
cambio de commit al reutilizar un checkout, fusion con Project/Version y
versions.json reales del repo.

    python3 -m unittest discover -s tests_pmt -v
"""

import csv
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pmt import batch_projects as bp  # noqa: E402
from pmt.merge_datasets import dataset_dirs, merge  # noqa: E402

PROJECTS = Path(__file__).resolve().parent.parent / "projects_v1"
SHA_A = "a" * 40
SHA_B = "b" * 40


def write_versions(d: Path, versions) -> None:
    (d / "versions.json").write_text(json.dumps({"versions": versions}), encoding="utf-8")


class LoadVersionsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_sin_fichero(self):
        self.assertEqual(bp.load_versions(self.tmp), [])

    def test_valido_y_id_como_texto(self):
        write_versions(self.tmp, [{"id": 8, "commit": SHA_A},
                                  {"id": "10", "commit": SHA_B,
                                   "overrides": {"cmake_flags": ["-DX=1"]}}])
        vs = bp.load_versions(self.tmp)
        self.assertEqual([v["id"] for v in vs], ["8", "10"])

    def test_errores(self):
        casos = [
            [{"id": "1", "commit": "abc123"}],                      # SHA corto
            [{"id": "1", "commit": SHA_A}, {"id": "1", "commit": SHA_B}],  # repetido
            [{"id": "a/b", "commit": SHA_A}],                       # id no valido
            [{"id": "1", "commit": SHA_A, "overrides": []}],        # overrides
        ]
        for versions in casos:
            write_versions(self.tmp, versions)
            with self.assertRaises(ValueError, msg=versions):
                bp.load_versions(self.tmp)

    def test_select(self):
        vs = [{"id": "1", "commit": SHA_A}, {"id": "2", "commit": SHA_B}]
        self.assertEqual(bp.select_versions(vs, [], False), ([None], []))
        self.assertEqual(bp.select_versions(vs, [], True), (vs, []))
        chosen, unknown = bp.select_versions(vs, ["2", "9"], False)
        self.assertEqual([v["id"] for v in chosen if v], ["2"])
        self.assertEqual(unknown, ["9"])


class RepoVersionsTest(unittest.TestCase):
    """Los versions.json del repo son validos y estan ordenados por fecha."""

    def test_versions_del_repo(self):
        files = sorted(PROJECTS.glob("*/versions.json"))
        self.assertTrue(files)
        for f in files:
            vs = bp.load_versions(f.parent)
            self.assertGreaterEqual(len(vs), 3, f)
            dates = [v["date"] for v in vs]
            self.assertEqual(dates, sorted(dates), f)
            for v in vs:
                self.assertTrue(v.get("label") and v.get("source"), (f, v["id"]))


def git(cwd: Path, *args) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True,
                          text=True).stdout.strip()


@unittest.skipIf(shutil.which("git") is None, "sin git")
class CloneSwitchTest(unittest.TestCase):
    """Reutilizar un checkout en otro commit debe cambiar al commit pedido
    (antes se reutilizaba tal cual y se mutaba la version equivocada)."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.origin = self.tmp / "origin"
        self.origin.mkdir()
        git(self.origin, "init", "-q")
        git(self.origin, "config", "user.email", "t@t")
        git(self.origin, "config", "user.name", "t")
        git(self.origin, "config", "uploadpack.allowAnySHA1InWant", "true")
        self.commits = []
        for i in range(2):
            (self.origin / "f.c").write_text(f"int v = {i};\n", encoding="utf-8")
            git(self.origin, "add", "f.c")
            git(self.origin, "commit", "-q", "-m", f"c{i}")
            self.commits.append(git(self.origin, "rev-parse", "HEAD"))
        self.url = self.origin.resolve().as_uri()
        self.progress = bp.Progress(self.tmp / "progress.log")

    def test_cambia_de_commit_y_restaura(self):
        repo = self.tmp / "work" / "repo"
        ok, detail = bp.clone_project(self.url, self.commits[0], repo, self.progress, 60)
        self.assertTrue(ok, detail)
        self.assertEqual(git(repo, "rev-parse", "HEAD"), self.commits[0])

        # mismo commit: se reutiliza, restaurando un fuente mutado
        (repo / "f.c").write_text("int v = 99;\n", encoding="utf-8")
        ok, detail = bp.clone_project(self.url, self.commits[0], repo, self.progress, 60)
        self.assertEqual((ok, detail), (True, "reutilizado"))
        self.assertEqual((repo / "f.c").read_text(encoding="utf-8"), "int v = 0;\n")

        # otro commit: se cambia y se limpian los no versionados
        (repo / "mutation.json").write_text("{}", encoding="utf-8")
        ok, detail = bp.clone_project(self.url, self.commits[1], repo, self.progress, 60)
        self.assertEqual((ok, detail), (True, "cambiado de commit"))
        self.assertEqual(git(repo, "rev-parse", "HEAD"), self.commits[1])
        self.assertEqual((repo / "f.c").read_text(encoding="utf-8"), "int v = 1;\n")
        self.assertFalse((repo / "mutation.json").exists())


def write_version_dir(root: Path, project: str, version: str, n_rows: int,
                      with_meta: bool = True) -> None:
    d = root / f"{project}_{version}"
    d.mkdir(parents=True)
    prefix = d.name
    with open(d / f"{prefix}_results.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["Class", "Count", "Status"])
        for i in range(n_rows):
            w.writerow(["src.f", str(i + 1), "KILLED" if i % 2 == 0 else "SURVIVED"])
    with open(d / f"{prefix}_test_map.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["TestMethod", "TestMethodCode"])
        w.writerow([f"ctest.{project}.t1", "['void t1()']"])
    with open(d / f"{prefix}_test_sources.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["TestMethod", "TestFile"])
        w.writerow([f"ctest.{project}.t1", "tests/t.c"])
    if with_meta:
        (d / f"{prefix}_meta.json").write_text(json.dumps(
            {"project": project, "version": version, "commit": SHA_A}), encoding="utf-8")


class MergeVersionsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def read(self, name):
        with open(self.tmp / name, encoding="utf-8", newline="") as fh:
            return list(csv.reader(fh))

    def test_orden_natural_y_columnas(self):
        write_version_dir(self.tmp, "libyang", "10", 2)
        write_version_dir(self.tmp, "libyang", "8", 3)
        write_version_dir(self.tmp, "aws-c-common", "1", 1, with_meta=False)
        (self.tmp / "otro").mkdir()  # directorio sin dataset: se ignora
        self.assertEqual([(p, v) for _, p, v in dataset_dirs(self.tmp)],
                         [("aws-c-common", "1"), ("libyang", "8"), ("libyang", "10")])
        self.assertEqual(merge(self.tmp), 0)

        res = self.read("pmt_dataset_results.csv")
        self.assertEqual(res[0], ["Project", "Version", "Class", "Count", "Status"])
        self.assertEqual(len(res) - 1, 6)
        self.assertEqual([r[:2] for r in res[1:]],
                         [["aws-c-common", "1"]] + [["libyang", "8"]] * 3
                         + [["libyang", "10"]] * 2)
        tm = self.read("pmt_dataset_test_map.csv")
        self.assertEqual(tm[0], ["Project", "Version", "TestMethod", "TestMethodCode"])
        # el mismo test aparece en cada version: se distingue por Project/Version
        self.assertEqual(sorted(tuple(r[:3]) for r in tm[1:] if r[0] == "libyang"),
                         [("libyang", "10", "ctest.libyang.t1"),
                          ("libyang", "8", "ctest.libyang.t1")])
        ts = self.read("pmt_dataset_test_sources.csv")
        self.assertEqual(ts[0], ["Project", "Version", "TestMethod", "TestFile"])
        meta = json.loads((self.tmp / "pmt_dataset_meta.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted(meta), ["libyang_10", "libyang_8"])

    def test_cabecera_distinta(self):
        write_version_dir(self.tmp, "libyang", "8", 1)
        write_version_dir(self.tmp, "libyang", "10", 1)
        p = self.tmp / "libyang_10" / "libyang_10_results.csv"
        p.write_text("Class,Otra\nx,y\n", encoding="utf-8")
        self.assertEqual(merge(self.tmp), 1)

    def test_vacio(self):
        self.assertEqual(merge(self.tmp), 1)


class ReportVersionsTest(unittest.TestCase):
    def test_reporte_por_version_y_compatibilidad(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        # reporte antiguo sin campo version: cuenta como version 1
        (tmp / "report.json").write_text(json.dumps(
            [{"project": "P", "ok": True, "stage": "completo"}]), encoding="utf-8")
        bp.write_report([bp.ProjectResult(project="P", version="8", ok=True),
                         bp.ProjectResult(project="P", version="10")], tmp)
        bp.write_report([bp.ProjectResult(project="P", version="10", ok=True)], tmp)
        data = json.loads((tmp / "report.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted((d["project"], d["version"], d["ok"]) for d in data),
                         [("P", "1", True), ("P", "10", True), ("P", "8", True)])
        self.assertIn("| P | 8 | OK |", (tmp / "report.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
