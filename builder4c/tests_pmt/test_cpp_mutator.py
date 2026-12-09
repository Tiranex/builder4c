"""Variantes de los operadores de Major en el mutador C/C++ (pmt.cpp_mutator):
LVR con POS/NEG, COR sobre condiciones simples, STD de ++/--, LOR/SOR/ORU
(variantes comprobadas con Major 3.0.1) y Before/After con el espaciado del
fuente.

    python3 -m unittest discover -s tests_pmt -v
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pmt.cpp_mutator import apply_mutant, generate_file_mutants  # noqa: E402


def mutants_on(src: str, line: int, op: str):
    return [(m.from_desc, m.to_desc, m.before, m.after)
            for m in generate_file_mutants(src, "src.x")
            if m.line == line and m.operator == op]


class LiteralValueReplacement(unittest.TestCase):
    SRC = """\
int f(int a) {
    int z = 0;
    int p = 5;
    int n = -3;
    unsigned u = 0u;
    double d = 0.0f;
    int h = 0x10;
    switch (a) { case 2: return -1; }
    return a - 1;
}
"""

    def test_zero_goes_to_pos_and_neg(self):
        self.assertEqual(mutants_on(self.SRC, 2, "LVR"),
                         [("0", "POS", "0", "1"), ("0", "NEG", "0", "-1")])

    def test_positive_goes_to_zero_and_neg(self):
        self.assertEqual(mutants_on(self.SRC, 3, "LVR"),
                         [("POS", "0", "5", "0"), ("POS", "NEG", "5", "-5")])

    def test_negative_literal_includes_minus(self):
        muts = [m for m in generate_file_mutants(self.SRC, "src.x")
                if m.line == 4 and m.operator == "LVR"]
        self.assertEqual([(m.from_desc, m.to_desc, m.before, m.after) for m in muts],
                         [("NEG", "0", "-3", "0"), ("NEG", "POS", "-3", "3")])
        self.assertIn("int n = 3;", apply_mutant(self.SRC, muts[1]))

    def test_literal_type_is_kept(self):
        self.assertIn(("0", "POS", "0u", "1u"), mutants_on(self.SRC, 5, "LVR"))
        self.assertIn(("0", "NEG", "0.0f", "-1.0f"), mutants_on(self.SRC, 6, "LVR"))
        self.assertIn(("POS", "0", "0x10", "0"), mutants_on(self.SRC, 7, "LVR"))

    def test_case_labels_and_binary_minus(self):
        # 'case 2' no se muta; 'return -1' es un literal negativo
        self.assertEqual(mutants_on(self.SRC, 8, "LVR"),
                         [("NEG", "0", "-1", "0"), ("NEG", "POS", "-1", "1")])
        # 'a - 1' es una resta: el 1 es POS, no NEG
        self.assertEqual(mutants_on(self.SRC, 9, "LVR"),
                         [("POS", "0", "1", "0"), ("POS", "NEG", "1", "-1")])


class BitwiseShiftUnary(unittest.TestCase):
    """LOR, SOR y ORU con las mismas variantes que genera Major (all.mml)."""
    SRC = """\
int f(int a, int b, unsigned m, int *p) {
    int x = a & b;
    int y = (a << 2) | (b >> 1);
    int z = a ^ b & m;
    int *q = &a;
    int w = -a + -(b + 1) - 1;
    int v = ~m;
    x &= b; x <<= 1;
    return x == y & z;
}
"""

    def test_lor_replaces_with_the_other_two(self):
        self.assertEqual(mutants_on(self.SRC, 2, "LOR"),
                         [("&", "|", "a & b", "a | b"), ("&", "^", "a & b", "a ^ b")])

    def test_lor_operands_follow_c_precedence(self):
        self.assertEqual(mutants_on(self.SRC, 3, "LOR"),
                         [("|", "&", "(a << 2) | (b >> 1)", "(a << 2) & (b >> 1)"),
                          ("|", "^", "(a << 2) | (b >> 1)", "(a << 2) ^ (b >> 1)")])
        self.assertIn(("^", "&", "a ^ b & m", "a & b & m"), mutants_on(self.SRC, 4, "LOR"))
        self.assertIn(("&", "|", "b & m", "b | m"), mutants_on(self.SRC, 4, "LOR"))
        self.assertIn(("&", "|", "x == y & z", "x == y | z"), mutants_on(self.SRC, 9, "LOR"))

    def test_address_of_and_compound_assignment_are_not_mutated(self):
        self.assertEqual(mutants_on(self.SRC, 5, "LOR"), [])
        self.assertEqual(mutants_on(self.SRC, 8, "LOR"), [])
        self.assertEqual(mutants_on(self.SRC, 8, "SOR"), [])

    def test_reference_declarators_are_not_lor(self):
        src = ("void g(int a, int b) {\n    auto const& r = v;\n    f(static_cast<T&>(x), a & b);\n"
               "    for (auto& e : xs) h(e);\n}\n")
        self.assertEqual([(m.line, m.before) for m in generate_file_mutants(src, "src.x")
                          if m.operator == "LOR"], [(3, "a & b"), (3, "a & b")])

    def test_sor_swaps_shifts(self):
        self.assertEqual(mutants_on(self.SRC, 3, "SOR"),
                         [("<<", ">>", "a << 2", "a >> 2"), (">>", "<<", "b >> 1", "b << 1")])

    def test_oru_variants_and_operand(self):
        self.assertEqual(mutants_on(self.SRC, 6, "ORU"),
                         [("-", "~", "-a", "~a"), ("-", "+", "-a", "+a"),
                          ("-", "~", "-(b + 1)", "~(b + 1)"), ("-", "+", "-(b + 1)", "+(b + 1)")])
        self.assertEqual(mutants_on(self.SRC, 7, "ORU"),
                         [("~", "-", "~m", "-m"), ("~", "+", "~m", "+m")])
        mut = [m for m in generate_file_mutants(self.SRC, "src.x")
               if m.line == 7 and m.operator == "ORU"][0]
        self.assertIn("int v = -m;", apply_mutant(self.SRC, mut))

    def test_oru_skips_literals_binary_minus_and_destructors(self):
        src = "int g(int a, T *o) {\n    int u = -1;\n    o->~T();\n    return a & -a;\n}\n"
        self.assertEqual([m for m in generate_file_mutants(src, "src.x")
                          if m.operator == "ORU"], [])


class ConditionalOperatorReplacement(unittest.TestCase):
    SRC = """\
int g(struct s *p, int c) {
    if (isLineBreak(c)) {
        return 1;
    }
    while (!p->ready) {
        step(p);
    }
    if (a == b) {
        return 2;
    }
    if (x && y) {
        return 3;
    }
    if (1) {
        return 4;
    }
    if (ns::ok(c)) {
        return 5;
    }
    return 0;
}
"""

    def test_simple_condition_to_true_false_like_major(self):
        self.assertEqual(mutants_on(self.SRC, 2, "COR"), [
            ("isLineBreak(c)", "TRUE", "isLineBreak(c)", "false"),
            ("isLineBreak(c)", "FALSE", "isLineBreak(c)", "true")])

    def test_negation_is_outside_the_span(self):
        self.assertEqual(mutants_on(self.SRC, 5, "COR"), [
            ("p->ready", "TRUE", "p->ready", "false"),
            ("p->ready", "FALSE", "p->ready", "true")])

    def test_compound_and_literal_conditions_are_skipped(self):
        self.assertEqual(mutants_on(self.SRC, 8, "COR"), [])
        # && ya tiene sus variantes COR; ninguna de condicion simple
        self.assertNotIn("x && y", [d[0] for d in mutants_on(self.SRC, 11, "COR")])
        self.assertEqual(mutants_on(self.SRC, 14, "COR"), [])

    def test_qualified_call_condition(self):
        self.assertEqual(mutants_on(self.SRC, 17, "COR")[0][:2], ("ns::ok(c)", "TRUE"))


class StatementDeletion(unittest.TestCase):
    SRC = """\
void h(int *v, struct st *s) {
    i++;
    --s->count;
    v[2]++;
    for (i = 0; i < 3; i++) {
        call(i);
    }
}
"""

    def test_increments_and_decrements(self):
        self.assertEqual(mutants_on(self.SRC, 2, "STD"), [("<INC>", "<NO-OP>", "i++", "<NO-OP>")])
        self.assertEqual(mutants_on(self.SRC, 3, "STD"),
                         [("<DEC>", "<NO-OP>", "--s->count", "<NO-OP>")])
        self.assertEqual(mutants_on(self.SRC, 4, "STD")[0][0], "<INC>")
        # el i++ de la cabecera de un for no es una sentencia
        self.assertEqual(mutants_on(self.SRC, 5, "STD"), [])


class SourceSpacing(unittest.TestCase):
    def test_before_after_keep_original_spacing(self):
        src = "int k(int start, int end) {\n    return 1+end-start;\n}\n"
        aor = mutants_on(src, 2, "AOR")
        self.assertIn(("+", "%", "1+end-start", "1%end-start"), aor)
        src = "int m(int c) {\n    return c <  0xC0;\n}\n"
        ror = mutants_on(src, 2, "ROR")
        self.assertIn(("<", "<=", "c <  0xC0", "c <=  0xC0"), ror)


class NullComparison(unittest.TestCase):
    """Como Major con referencias (x == null): solo TRUE/FALSE."""

    def test_pointer_against_null_only_true_false(self):
        src = ("int f(int *p, int *q) {\n"
               "    if (p == NULL) return 1;\n"
               "    if (nullptr != q) return 2;\n"
               "    return p == (void *)0;\n"
               "}\n")
        self.assertEqual([(f, t) for f, t, _, _ in mutants_on(src, 2, "ROR")],
                         [("==", "FALSE")])
        self.assertEqual([(f, t) for f, t, _, _ in mutants_on(src, 3, "ROR")],
                         [("!=", "TRUE")])
        self.assertEqual([(f, t) for f, t, _, _ in mutants_on(src, 4, "ROR")],
                         [("==", "FALSE")])

    def test_other_comparisons_keep_all_variants(self):
        src = "int g(int *p, int n) {\n    return f(NULL) == n;\n}\n"
        self.assertEqual(sorted(t for _, t, _, _ in mutants_on(src, 2, "ROR")),
                         ["<=", ">=", "FALSE"])


class BoolLiterals(unittest.TestCase):
    """C sin <stdbool.h>: TRUE/FALSE se escriben 1/0 (bool_literals)."""
    SRC = "int f(int a, int b) {\n    if (ok(a)) return 1;\n    return a == b && b;\n}\n"

    def test_default_true_false(self):
        afters = {m.after for m in generate_file_mutants(self.SRC, "src.x")
                  if m.to_desc in ("TRUE", "FALSE")}
        self.assertEqual(afters, {"true", "false"})

    def test_c_int_literals(self):
        muts = [m for m in generate_file_mutants(self.SRC, "src.x", ("1", "0"))
                if m.to_desc in ("TRUE", "FALSE")]
        self.assertTrue(muts)
        self.assertTrue(all(m.after == m.replacement and m.after in ("1", "0") for m in muts))
        # COR de condicion simple: TRUE <-> After=0, como Major
        self.assertIn(("ok(a)", "TRUE", "0"),
                      [(m.from_desc, m.to_desc, m.after) for m in muts])
        self.assertIn("    if (0) return 1;", apply_mutant(self.SRC, next(
            m for m in muts if m.from_desc == "ok(a)" and m.to_desc == "TRUE")))


if __name__ == "__main__":
    unittest.main()
