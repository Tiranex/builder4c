"""Nombres de test del dataset (pmt.test_naming): el fichero del test como
"clase", sin puntos en la parte de metodo y sin duplicados.

    python3 -m unittest discover -s tests_pmt -v
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pmt.test_naming import dataset_test_names  # noqa: E402
from pmt.test_source_map import TestSource  # noqa: E402


class DatasetTestNames(unittest.TestCase):
    def test_file_is_the_class(self):
        tmap = {1: "ctest.aws-c-common[test_hash_table_eq]",
                2: "ctest.libyang[utest_schema/test_identity]",
                3: "ctest.Catch2[RunTests/Exception as a value (e.g. in X) can be stringified]",
                4: "ctest.libyang[utest_orphan]"}
        src = {1: TestSource("test_hash_table_eq", file="tests/hash_table_test.c"),
               2: TestSource("utest_schema/test_identity",
                             file="tests/utests/schema/test_schema_stmts.c"),
               3: TestSource("RunTests/x", file="tests/SelfTest/ToStringGeneral.tests.cpp"),
               4: TestSource("utest_orphan")}
        names = dataset_test_names(tmap, src)
        self.assertEqual(names[1], "tests.hash_table_test.test_hash_table_eq")
        self.assertEqual(names[2], "tests.utests.schema.test_schema_stmts.test_identity")
        self.assertEqual(names[3], "tests.SelfTest.ToStringGeneral.tests."
                                   "Exception as a value (e_g_ in X) can be stringified")
        # sin fichero enlazado: la clase de antes
        self.assertEqual(names[4], "ctest.libyang.utest_orphan")
        for n in names.values():
            self.assertNotIn(".", n.rpartition(".")[2])

    def test_case_with_slashes_is_not_cut(self):
        # gtest parametrizado y casos de Catch2 con '/': el caso completo
        tmap = {1: "ctest.SPIRV-Tools[test_opt/TestCase/FoldTest.Case/0]",
                2: "ctest.SPIRV-Tools[test_opt/TestCase/FoldTest.Case/1]",
                3: "ctest.Catch2[RunTests/X/level/1/b]"}
        src = {1: TestSource("test_opt/TestCase/FoldTest.Case/0", file="test/opt/fold_test.cpp"),
               2: TestSource("test_opt/TestCase/FoldTest.Case/1", file="test/opt/fold_test.cpp"),
               3: TestSource("RunTests/X/level/1/b", file="tests/SelfTest/Misc.tests.cpp")}
        self.assertEqual(dataset_test_names(tmap, src),
                         {1: "test.opt.fold_test.TestCase_FoldTest_Case_0",
                          2: "test.opt.fold_test.TestCase_FoldTest_Case_1",
                          3: "tests.SelfTest.Misc.tests.X_level_1_b"})

    def test_duplicates_are_numbered(self):
        tmap = {1: "ctest.P[bin_a/case]", 2: "ctest.P[bin_b/case]"}
        src = {1: TestSource("bin_a/case", file="t/x.c"), 2: TestSource("bin_b/case", file="t/x.c")}
        self.assertEqual(dataset_test_names(tmap, src), {1: "t.x.case", 2: "t.x.case_2"})

    def test_without_sources_keeps_major_style(self):
        self.assertEqual(dataset_test_names({1: "tests.test_calc[test_add]"}, None),
                         {1: "tests.test_calc.test_add"})


if __name__ == "__main__":
    unittest.main()
