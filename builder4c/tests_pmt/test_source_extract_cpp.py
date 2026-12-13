"""Casos C++ modernos en el extractor (pmt.source_extract): raw strings y
separadores de digitos (C++14), que antes desincronizaban el enmascarado de
cadenas y hacian que no se extrajera la funcion.

    python3 -m unittest discover -s tests_pmt -v
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pmt.source_extract import (  # noqa: E402
    extract_enclosing_method,
    mask_comments_and_strings,
)

RAW_STRING_CPP = '''\
TEST_CASE("raw strings", "[x]") {
    CHECK(convert(""_sr) == R"("")"s);
    CHECK(convert("{"_sr) == R"xy({ "a" })xy"s);
}

int after(int a) {
    return a + 1;
}
'''

DIGITS_CPP = '''\
int big() {
    int n = 1'000'000;
    unsigned m = 0xFF'FF;
    char c = '{';
    return n + m + c;
}

int next(int a) {
    return a;
}
'''


class ModernCppExtraction(unittest.TestCase):
    def test_mask_raw_string_keeps_offsets(self):
        src = 'x = R"xy(a"b)c)xy"; y = 1;'
        masked = mask_comments_and_strings(src)
        self.assertEqual(len(masked), len(src))
        self.assertTrue(masked.endswith('"; y = 1;'))
        self.assertNotIn("a", masked[4:18])

    def test_raw_string_function_extracted(self):
        e = extract_enclosing_method(RAW_STRING_CPP, 2)
        self.assertIsNotNone(e)
        self.assertEqual((e.start_line, e.end_line), (1, 3))
        e = extract_enclosing_method(RAW_STRING_CPP, 7)
        self.assertEqual(e.lines[0], "int after(int a) {")

    def test_digit_separators_are_not_char_literals(self):
        masked = mask_comments_and_strings(DIGITS_CPP)
        self.assertIn("1'000'000", masked)
        self.assertIn("0xFF'FF", masked)
        e = extract_enclosing_method(DIGITS_CPP, 3)
        self.assertEqual((e.start_line, e.end_line), (1, 5))
        e = extract_enclosing_method(DIGITS_CPP, 9)
        self.assertEqual(e.lines[0], "int next(int a) {")


MACRO_H = """\
#define TEST_LEVEL_FILTER(log_level, expected, action_fn)                     \\
    static int s_filter_##log_level##_##action_fn(void *ctx) {                \\
        (void)ctx;                                                            \\
        return do_log_test(log_level, expected, action_fn);                   \\
    }                                                                         \\
    AWS_TEST_CASE(test_filter_##log_level##_##action_fn, s_filter_##log_level##_##action_fn);
"""

MACRO_C = """\
#include "util.h"

static void s_all(int level) {
    log_all(level);
}

TEST_LEVEL_FILTER(AWS_LL_NONE, "", s_all)
"""


class MacroGeneratedTests(unittest.TestCase):
    def test_macro_test_is_indexed_and_expanded(self):
        import tempfile
        from pmt.test_source_map import TestIndex, resolve_test, CtestTest
        from pmt.dataset import test_code_from_source
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / "tests").mkdir()
            (repo / "tests" / "util.h").write_text(MACRO_H, encoding="utf-8")
            (repo / "tests" / "filter_test.c").write_text(MACRO_C, encoding="utf-8")
            idx = TestIndex(repo)
            name = "test_filter_AWS_LL_NONE_s_all"
            self.assertIn(name, idx.macro_generated)
            ts = resolve_test(name, CtestTest(name, ["/b/tests", name]), idx)
            self.assertEqual((ts.strategy, ts.granularity, ts.file, ts.line),
                             ("aws_test_macro", "macro", "tests/filter_test.c", 7))
            code = test_code_from_source(repo, ts) or []
            self.assertEqual(code[0], 'TEST_LEVEL_FILTER(AWS_LL_NONE, "", s_all)')
            self.assertIn("static int s_filter_AWS_LL_NONE_s_all(void *ctx) {", code)
            self.assertIn('return do_log_test(AWS_LL_NONE, "", s_all);', code)
            self.assertIn("static void s_all(int level) {", code)
            self.assertIn("log_all(level);", code)


MACRO_LOOP_C = """\
static LY_ERR
bits_add_item(uint32_t position, struct lysc_type_bits *type, char *bitmap)
{
    LY_ARRAY_COUNT_TYPE u;
    struct lysc_type_bitenum_item *bit;

    LY_ARRAY_FOR(type->bits, u) {
        if (position == type->bits[u].position) {
            bit = &type->bits[u];
            break;
        }
    }
    return LY_SUCCESS;
}

int other(int a) {
    cJSON_ArrayForEach(value, cjson) {
        a++;
    }
    return a;
}
"""

LOCAL_CLASS_CPP = """\
int outer(int a) {
    struct Local {
        int twice(int x) {
            return x * 2;
        }
    };
    return Local().twice(a);
}
"""

MEMBERS_CPP = """\
namespace Catch {
    bool TrackerBase::isComplete() const {
        return m_runState == CompletedSuccessfully;
    }

    struct SectionTracker : TrackerBase {
        bool isComplete() const {
            return m_complete;
        }
        struct Inner {
            int depth(int n) {
                return n + 1;
            }
        };
    };

    void hexEscapeChar(std::ostream& os, unsigned char c) {
        os << c;
    }
}

int aws_hash_table_eq(const struct aws_hash_table *a, const struct aws_hash_table *b,
                      aws_hash_callback_eq_fn *value_eq) {
    return a == b;
}

void sized(char buf[16], std::string, const char * const *argv) {
    buf[0] = 0;
}
"""


class FunctionDetection(unittest.TestCase):
    def test_macro_loop_is_not_a_function(self):
        from pmt.source_extract import find_functions
        names = [f.name for f in find_functions(MACRO_LOOP_C)]
        self.assertEqual(names, ["bits_add_item", "other"])
        # un mutante dentro del bucle pertenece a la funcion entera
        e = extract_enclosing_method(MACRO_LOOP_C, 9)
        self.assertEqual((e.start_line, e.end_line), (2, 13))
        self.assertEqual(9 - e.start_line, 7)
        e = extract_enclosing_method(MACRO_LOOP_C, 18)
        self.assertEqual(e.lines[0], "int other(int a) {")

    def test_local_class_method_is_still_a_function(self):
        from pmt.source_extract import find_functions
        funcs = {f.name: f for f in find_functions(LOCAL_CLASS_CPP)}
        self.assertEqual(set(funcs), {"outer", "twice"})
        self.assertEqual(funcs["twice"].qualified_signature, "Local::twice(int)")
        e = extract_enclosing_method(LOCAL_CLASS_CPP, 4)
        self.assertEqual(e.lines[0], "int twice(int x) {")

    def test_qualified_signatures_and_param_types(self):
        from pmt.source_extract import find_functions
        sigs = [f.qualified_signature for f in find_functions(MEMBERS_CPP)]
        self.assertEqual(sigs, [
            "TrackerBase::isComplete()",
            "SectionTracker::isComplete()",
            "SectionTracker::Inner::depth(int)",
            "hexEscapeChar(std::ostream&,unsigned char)",
            "aws_hash_table_eq(const struct aws_hash_table*,const struct aws_hash_table*,"
            "aws_hash_callback_eq_fn*)",
            "sized(char[16],std::string,const char*const*)",
        ])
        # la firma sin calificar se mantiene (enlace de tests por nombre)
        self.assertEqual(find_functions(MEMBERS_CPP)[0].signature, "isComplete()")


CTOR_INIT_CPP = '''\
namespace Catch {
    Columns::iterator::iterator( Columns const& columns, EndTag )
    :   m_columns( columns.m_columns ),
        m_activeIterators( m_columns.size() ) {
        int x = 1;
    }
    JsonReporter::JsonReporter( ReporterConfig&& config ):
        StreamingReporterBase{ CATCH_MOVE( config ) } {
        m_flag = true;
    }
    struct S : Base {
    public:
        S(int a) noexcept : Base(a), m_v{ { 1, 2 } }, m_w{} {
            go(a);
        }
        int f(int b) const { return b ? 1 : 2; }
    };
}
'''


class ConstructorInitializerList(unittest.TestCase):
    """La ventana de un constructor empieza en su firma, no en el ultimo
    inicializador; los miembros con llaves no abren un bloque."""

    def test_signature_and_window(self):
        from pmt.source_extract import find_functions
        funcs = find_functions(CTOR_INIT_CPP)
        self.assertEqual(
            [(f.qualified_signature, f.header_line, f.close_brace_line) for f in funcs],
            [("Columns::iterator::iterator(Columns const&,EndTag)", 2, 6),
             ("JsonReporter::JsonReporter(ReporterConfig&&)", 7, 10),
             ("S::S(int)", 13, 15),
             ("S::f(int)", 16, 16)])
        e = extract_enclosing_method(CTOR_INIT_CPP, 5)
        self.assertEqual(e.lines[0], "Columns::iterator::iterator( Columns const& columns, EndTag )")
        self.assertEqual(5 - e.start_line, 3)
        self.assertEqual(extract_enclosing_method(CTOR_INIT_CPP, 9).start_line, 7)


SPECIALIZATION_CPP = '''\
template <typename T> struct cache_accessor;
template <> struct cache_accessor<float> {
  static int compute_mul(int u) { return u * 2; }
};
template <> struct cache_accessor< unsigned long , 2 > : base<int> {
  static int compute_mul(int u) { return u * 3; }
};
template <typename T> struct holder<T*> {
  T* get() { return p; }
};
auto cache_accessor<float>::other(int u) -> int { return u; }
'''

JAVA_GENERIC = '''\
class Box<T> extends Base<T> {
    T get() { return value; }
}
'''


class TemplateSpecialization(unittest.TestCase):
    """Los metodos de especializaciones distintas de una plantilla no
    comparten calificador (fmt: cache_accessor<float> / <double>)."""

    def test_specialization_args_in_qualifier(self):
        from pmt.source_extract import find_functions
        sigs = [f.qualified_signature for f in find_functions(SPECIALIZATION_CPP)]
        self.assertEqual(sigs, [
            "cache_accessor<float>::compute_mul(int)",
            "cache_accessor<unsigned long,2>::compute_mul(int)",
            "holder<T*>::get()",
            "cache_accessor<float>::other(int)",
        ])

    def test_java_generic_class_unchanged(self):
        from pmt.source_extract import find_functions
        self.assertEqual([f.qualified_signature for f in find_functions(JAVA_GENERIC)],
                         ["Box::get()"])


if __name__ == "__main__":
    unittest.main()


class PreprocessorEdgeCasesTest(unittest.TestCase):
    """Casos de libevent: ramas de #ifdef con parentesis desequilibrados y
    firmas partidas con `\\`."""

    def test_ifdef_con_parentesis_desequilibrados(self):
        from pmt.source_extract import find_functions
        src = (
            "static void a(void)\n{\n"
            "#ifdef WNOWAIT\n"
            "\tif ((waitpid(pid, &s, WNOWAIT) == -1 && errno == EINVAL) &&\n"
            "#else\n"
            "\tif (\n"
            "#endif\n"
            "\t    waitpid(pid, &s, 0) == -1) {\n\t\texit(1);\n\t}\n}\n"
            "static void b(void *ptr)\n{\n\tg(ptr);\n}\n")
        names = [(f.name, f.header_line, f.close_brace_line) for f in find_functions(src)]
        self.assertEqual(names, [("a", 1, 11), ("b", 12, 15)])

    def test_firma_partida_con_barra(self):
        from pmt.source_extract import find_functions
        src = "static void t(void *arg)\\\n{ impl(arg, 0); }\nstatic void u(void)\n{ }\n"
        self.assertEqual([(f.name, f.header_line) for f in find_functions(src)],
                         [("t", 1), ("u", 3)])

    def test_define_multilinea_no_es_funcion(self):
        from pmt.source_extract import find_functions
        src = ("#define MK(n) \\\n  static void n(void) \\\n  { f(); }\n"
               "MK(x)\nint g(int a)\n{\n  return a;\n}\n")
        self.assertEqual([f.name for f in find_functions(src)], ["g"])
