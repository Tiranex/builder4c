"""Nombre de cada caso de prueba en el dataset (TestMethod, Tests,
KillingTests, PassingTests), con la forma `Clase.metodo` del dataset Java.

En Java la clase del test es la clase JUnit (`paquete.ClaseTest.metodo`) y
aporta informacion sobre la unidad probada. En C/C++ los tests se ejecutan
por su nombre en CTest (`ctest.<proyecto>[binario/caso]` en el testMap.csv
raw, que no cambia: es lo que se reejecuta). Para el dataset la "clase" es
el fichero que define el test, igual que `Class` es la ruta del fichero
fuente mutado:

    tests/hash_table_test.c + test_hash_table_eq
        -> tests.hash_table_test.test_hash_table_eq
    tests/utests/schema/test_schema_stmts.c + utest_schema/test_identity
        -> tests.utests.schema.test_schema_stmts.test_identity

La parte de metodo es el nombre del caso (sin el binario que lo ejecuta,
completo aunque lleve '/') y nunca lleva puntos ni barras: '.' y '/' -> '_'
(`Prefix/Suite.Name/3` -> `Prefix_Suite_Name_3`), de modo que el ultimo '.' separa siempre
clase y metodo. Si dos tests quedan con el mismo nombre se numeran (_2,
_3...) por TestNo. Sin test_sources.csv (demo, Java) se usa el nombre del
testMap como hasta ahora (`Clase[metodo]` -> `Clase.metodo`).
"""

from pathlib import Path
from typing import Dict, Optional

from .major_format import dotted_test_name, read_test_map, split_test_name


def class_name_for_file(rel: str) -> str:
    """'tests/hash_table_test.c' -> 'tests.hash_table_test'."""
    p = Path(rel)
    return ".".join(p.with_suffix("").parts)


def dataset_test_names(test_map: Dict[int, str], sources: Optional[Dict] = None
                       ) -> Dict[int, str]:
    """{TestNo: nombre en el dataset}. `sources` es {TestNo: TestSource}
    (pmt.test_source_map) o None."""
    if not sources:
        return {no: dotted_test_name(name) for no, name in test_map.items()}
    out: Dict[int, str] = {}
    used = set()
    for no in sorted(test_map):
        cls, run_id = split_test_name(test_map[no])
        run_id = run_id or test_map[no]
        ts = sources.get(no)
        if ts is not None and ts.file:
            cls = class_name_for_file(ts.file)
        # el caso es todo lo que sigue al binario: un caso con '/' (gtest
        # parametrizado `Prefix/Suite.Name/3`, Catch2 `X/level/1/b`) no se
        # recorta a su ultimo tramo
        _base, sep, sub = run_id.partition("/")
        case = sub if sep and sub else (run_id.rpartition("/")[2] or run_id)
        name = f"{cls}.{case.replace('.', '_').replace('/', '_')}"
        unique, k = name, 2
        while unique in used:
            unique, k = f"{name}_{k}", k + 1
        used.add(unique)
        out[no] = unique
    return out


def load_dataset_test_names(raw_dir: Path) -> Dict[int, str]:
    """Nombres del dataset para un raw: testMap.csv + test_sources.csv."""
    test_map = read_test_map(raw_dir / "testMap.csv")
    sources = None
    ts_path = raw_dir / "test_sources.csv"
    if ts_path.is_file():
        from .test_source_map import read_test_sources_csv
        sources = read_test_sources_csv(ts_path)
    return dataset_test_names(test_map, sources)
