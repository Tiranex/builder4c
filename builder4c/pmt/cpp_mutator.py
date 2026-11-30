"""Generacion de mutantes para C++ imitando los operadores de Major.

Operadores implementados (mismos nombres que en mutants.log de Major):

  ROR  operadores relacionales:  == != < <= > >=  (incluye variantes
       TRUE/FALSE que sustituyen la comparacion completa)
  AOR  operadores aritmeticos binarios:  + - * / %
  COR  conectores logicos && y ||  (variantes LHS, RHS, TRUE/FALSE y
       cambio de operador con el operando derecho entre parentesis,
       igual que Major: a || b -> a != (b)); ademas la condicion simple
       de un if/while (sin operadores: x, f(c), a.b()) -> TRUE/FALSE.
       Como en el mutants.log de Major, la etiqueta TRUE acompana a
       After=false y FALSE a After=true.
  LVR  literales: true<->false; 0 -> POS(1)/NEG(-1); positivo -> 0/NEG;
       negativo (-x) -> 0/POS
  STD  borrado de sentencias completas de una linea: llamadas (<CALL>),
       asignaciones (<ASSIGN>) e incrementos/decrementos (<INC>/<DEC>)
       -> <NO-OP>

Los mutantes se generan de forma puramente textual dentro de cuerpos de
funcion; el runner los filtra despues compilando cada uno (los que no
compilan se descartan, aproximando el que Major solo produzca mutantes
tipados validos).
"""

import dataclasses
import re
from dataclasses import dataclass
from typing import List, Optional, Set, Tuple

from .source_extract import FunctionBlock, find_functions, mask_comments_and_strings

# precedencia no necesaria: los limites de operando se definen por conjuntos
# de tokens de parada especificos de cada operador (ver _operand_span)

ROR_REPLACEMENTS = {
    "==": ["<=", ">=", "FALSE"],
    "!=": ["<", ">", "TRUE"],
    "<":  ["!=", "<=", "FALSE"],
    "<=": ["<", "==", "TRUE"],
    ">":  ["!=", ">=", "FALSE"],
    ">=": [">", "==", "TRUE"],
}
AOR_OPS = ["+", "-", "*", "/", "%"]
COR_REPLACEMENTS = {
    "&&": ["==", "LHS", "RHS", "FALSE"],
    "||": ["!=", "LHS", "RHS", "TRUE"],
}

RELATIONAL = set(ROR_REPLACEMENTS)
LOGICAL = set(COR_REPLACEMENTS)
ASSIGN_OPS = {"=", "+=", "-=", "*=", "/=", "%=", "&=", "|=", "^=", "<<=", ">>="}
_BOUNDARY = {";", ",", "{", "}", "?", ":", "return", "case", "throw"}

_TOKEN_RE = re.compile(
    r"""
      '(?:\\.|[^'\\])*'
    | "(?:\\.|[^"\\])*"
    | \d(?:[\w.]|[eE][+-])*
    | [A-Za-z_]\w*
    | <<=|>>=|->\*|\.\.\.|::|->|\+\+|--|<<|>>|<=|>=|==|!=|&&|\|\||\+=|-=|\*=|/=|%=|&=|\|=|\^=
    | \S
    """,
    re.VERBOSE,
)

_STD_CALL_RE = re.compile(
    r"^([A-Za-z_]\w*(?:(?:\.|->|::)[A-Za-z_~]\w*)*)\s*\(.*\)\s*;$")
_STD_ASSIGN_RE = re.compile(
    r"^([A-Za-z_]\w*(?:(?:\.|->|::)[A-Za-z_]\w*|\[[^\]]+\])*)\s*"
    r"(=|\+=|-=|\*=|/=|%=|&=|\|=|\^=)\s*[^=].*;$")
_LVALUE = r"[A-Za-z_]\w*(?:(?:\.|->)[A-Za-z_]\w*|\[[^\]]+\])*"
_STD_INC_RE = re.compile(rf"^(?:(\+\+|--)\s*{_LVALUE}|{_LVALUE}\s*(\+\+|--))\s*;$")
_STD_FORBIDDEN = re.compile(r"\b(return|if|else|for|while|do|switch|case|break|"
                            r"continue|throw|goto|new|delete)\b")


@dataclass(frozen=True)
class CppMutant:
    operator: str      # ROR/AOR/COR/LVR/STD
    from_desc: str
    to_desc: str
    class_name: str
    method_sig: str
    line: int          # 1-based en el fichero
    before: str
    after: str
    start_off: int     # span de reemplazo (offsets absolutos en el fichero)
    end_off: int
    replacement: str


def apply_mutant(text: str, mutant: CppMutant) -> str:
    return text[:mutant.start_off] + mutant.replacement + text[mutant.end_off:]


@dataclass
class _Tok:
    text: str
    start: int  # offset absoluto en el fichero
    end: int


def _tokenize_span(code_text: str, op_mask: str, start: int, end: int) -> List[_Tok]:
    """Tokens del rango [start,end). `code_text` conserva literales,
    `op_mask` tiene ademas los literales enmascarados (para saber si un token
    es realmente codigo y no parte de una cadena)."""
    tokens = []
    for m in _TOKEN_RE.finditer(code_text, start, end):
        tokens.append(_Tok(m.group(0), m.start(), m.end()))
    return tokens


def _is_code(tok: _Tok, op_mask: str) -> bool:
    """True si el token existe igual en la mascara sin literales (no esta
    dentro de una cadena ni comentario)."""
    return op_mask[tok.start:tok.end] == tok.text


def _operand_span(tokens: List[_Tok], op_idx: int, stop_ops: Set[str]
                  ) -> Optional[Tuple[int, int]]:
    """Indices (incluidos) de los tokens que forman los operandos izquierdo y
    derecho del operador binario en `op_idx`. Delimita por tokens de parada a
    profundidad 0 de parentesis/corchetes."""
    # izquierda
    depth = 0
    left = op_idx
    i = op_idx - 1
    while i >= 0:
        t = tokens[i].text
        if t in (")", "]"):
            depth += 1
        elif t in ("(", "["):
            if depth == 0:
                break
            depth -= 1
        elif depth == 0 and (t in stop_ops or t in _BOUNDARY or t in ASSIGN_OPS):
            break
        left = i
        i -= 1
    # derecha
    depth = 0
    right = op_idx
    i = op_idx + 1
    while i < len(tokens):
        t = tokens[i].text
        if t in ("(", "["):
            depth += 1
        elif t in (")", "]"):
            if depth == 0:
                break
            depth -= 1
        elif depth == 0 and (t in stop_ops or t in _BOUNDARY or t in ASSIGN_OPS):
            break
        right = i
        i += 1
    if left == op_idx or right == op_idx:
        return None
    return left, right


def _span_text(text: str, tokens: List[_Tok], first: int, last: int) -> str:
    """Texto exacto del fuente entre dos tokens (mismo espaciado que la
    linea original, como Body)."""
    return text[tokens[first].start:tokens[last].end]


def _is_unary_context(tokens: List[_Tok], idx: int) -> bool:
    """True si el token en idx (+,-,*,&) actua como operador unario."""
    if idx == 0:
        return True
    prev = tokens[idx - 1].text
    return (prev in _BOUNDARY or prev in ASSIGN_OPS or prev in RELATIONAL
            or prev in LOGICAL or prev in ("(", "[", "!", "~")
            or prev in AOR_OPS or prev in ("&&", "||", "<<", ">>"))


def generate_file_mutants(text: str, class_name: str,
                          bool_literals: Tuple[str, str] = ("true", "false")
                          ) -> List[CppMutant]:
    """Genera todos los mutantes candidatos de un fichero fuente C++.

    `bool_literals` es el texto que se escribe para TRUE/FALSE. En C sin
    <stdbool.h> (libyang) `true`/`false` no existen y el mutante no
    compilaria: ahi se usa ("1", "0"), el equivalente en C."""
    op_mask = mask_comments_and_strings(text)                 # sin literales
    code_mask = mask_comments_and_strings(text, keep_strings=True)
    lines = text.splitlines(keepends=True)
    line_offsets = []
    off = 0
    for l in lines:
        line_offsets.append(off)
        off += len(l)

    functions = find_functions(text)
    mutants: List[CppMutant] = []
    seen: Set[Tuple] = set()

    def add(m: CppMutant) -> None:
        key = (m.operator, m.to_desc, m.start_off, m.end_off, m.replacement)
        if key not in seen:
            seen.add(key)
            mutants.append(m)

    for func in functions:
        for line_no in range(func.open_brace_line, func.close_brace_line + 1):
            if line_no - 1 >= len(lines):
                break
            l_start = line_offsets[line_no - 1]
            l_end = l_start + len(lines[line_no - 1])
            tokens = [t for t in _tokenize_span(code_mask, op_mask, l_start, l_end)
                      if t.text.strip()]
            code_tokens = [t for t in tokens if _is_code(t, op_mask)
                           or t.text[0] in "'\""]
            _gen_binary_ops(text, op_mask, code_tokens, func, class_name,
                            line_no, add)
            _gen_cor_condition(text, op_mask, code_tokens, func, class_name,
                               line_no, add)
            _gen_lvr(text, op_mask, code_tokens, func, class_name, line_no, add)
            _gen_std(text, op_mask, code_tokens, func, class_name, line_no,
                     l_start, l_end, add)
    if tuple(bool_literals) != ("true", "false"):
        lit = {"true": bool_literals[0], "false": bool_literals[1]}
        mutants = [dataclasses.replace(m, after=lit[m.replacement],
                                       replacement=lit[m.replacement])
                   if m.to_desc in ("TRUE", "FALSE") and m.replacement in lit
                   and m.after == m.replacement else m
                   for m in mutants]
    return mutants


_NULL_LITERAL_RE = re.compile(r"^\(*\s*(?:NULL|nullptr|\(\s*void\s*\*\s*\)\s*0)\s*\)*$")


def _is_null_literal(operand: str) -> bool:
    return bool(_NULL_LITERAL_RE.match(operand.strip()))


def _gen_binary_ops(text, op_mask, tokens, func, class_name, line_no, add):
    for idx, tok in enumerate(tokens):
        op = tok.text
        if op_mask[tok.start:tok.end] != op:
            continue  # dentro de literal
        if op in RELATIONAL:
            stop = RELATIONAL | LOGICAL | {"!"}
            table = ROR_REPLACEMENTS[op]
            kind = "ROR"
        elif op in AOR_OPS:
            if _is_unary_context(tokens, idx):
                continue
            stop = RELATIONAL | LOGICAL | {"!", "<<", ">>"}
            table = [o for o in AOR_OPS if o != op]
            kind = "AOR"
        elif op in LOGICAL:
            stop = {"&&", "||"}
            table = COR_REPLACEMENTS[op]
            kind = "COR"
        else:
            continue
        span = _operand_span(tokens, idx, stop)
        if span is None:
            continue
        left, right = span
        before = _span_text(text, tokens, left, right)
        expr_start, expr_end = tokens[left].start, tokens[right].end
        lhs = _span_text(text, tokens, left, idx - 1)
        rhs = _span_text(text, tokens, idx + 1, right)
        if kind == "ROR" and op in ("==", "!=") and (
                _is_null_literal(lhs) or _is_null_literal(rhs)):
            # comparacion de punteros con NULL: como Major con referencias
            # (x == null), solo la variante TRUE/FALSE; <, <=, >, >= no
            # tienen sentido para un puntero nulo
            table = [r for r in table if r in ("TRUE", "FALSE")]

        for repl in table:
            if repl == "TRUE":
                add(CppMutant(kind, op, "TRUE", class_name, func.qualified_signature,
                              line_no, before, "true", expr_start, expr_end,
                              "true"))
            elif repl == "FALSE":
                add(CppMutant(kind, op, "FALSE", class_name, func.qualified_signature,
                              line_no, before, "false", expr_start, expr_end,
                              "false"))
            elif repl == "LHS":
                add(CppMutant(kind, op, "LHS", class_name, func.qualified_signature,
                              line_no, before, lhs, expr_start, expr_end, lhs))
            elif repl == "RHS":
                add(CppMutant(kind, op, "RHS", class_name, func.qualified_signature,
                              line_no, before, rhs, expr_start, expr_end, rhs))
            elif kind == "COR":
                # cambio de conector: a || b -> a != (b), como Major
                after = f"{lhs} {repl} ({rhs})"
                add(CppMutant(kind, op, repl, class_name, func.qualified_signature,
                              line_no, before, after, expr_start, expr_end,
                              after))
            else:
                # solo cambia el operador: el resto conserva el espaciado
                after = text[expr_start:tok.start] + repl + text[tok.end:expr_end]
                add(CppMutant(kind, op, repl, class_name, func.qualified_signature,
                              line_no, before, after, tok.start, tok.end, repl))


# operadores que impiden que una condicion sea "simple" (ya las mutan
# ROR/COR/AOR o no son booleanas)
_NON_ATOMIC = RELATIONAL | LOGICAL | ASSIGN_OPS | set(AOR_OPS) | {
    "?", ":", "&", "|", "^", "<<", ">>", ",", "~", "++", "--"}
_BOOL_LITERALS = {"true", "false"}


def _gen_cor_condition(text, op_mask, tokens, func, class_name, line_no, add):
    """COR sobre la condicion simple de un if/while: `if (ready)`,
    `while (!isEnd(c))` -> la expresion (sin el '!') pasa a true/false.
    Etiquetas como Major: to=TRUE con After=false y to=FALSE con After=true."""
    for idx, tok in enumerate(tokens):
        if tok.text not in ("if", "while") or idx + 1 >= len(tokens) \
                or tokens[idx + 1].text != "(":
            continue
        # parentesis de cierre de la condicion en la misma linea
        depth, close = 0, -1
        for j in range(idx + 1, len(tokens)):
            t = tokens[j].text
            if t in ("(", "["):
                depth += 1
            elif t in (")", "]"):
                depth -= 1
                if depth == 0:
                    close = j
                    break
        if close == -1:
            continue
        first, last = idx + 2, close - 1
        while first <= last and tokens[first].text == "!":
            first += 1
        if first > last:
            continue
        inner = tokens[first:last + 1]
        if len(inner) == 1 and (inner[0].text in _BOOL_LITERALS
                                or inner[0].text[0].isdigit()
                                or inner[0].text[0] in "'\""):
            continue   # literal: lo cubre LVR
        if not (inner[0].text[0].isalpha() or inner[0].text[0] == "_"):
            continue   # empieza por '(' (cast/agrupacion), '*', '&'...
        depth, atomic = 0, True
        for t in inner:
            if t.text in ("(", "["):
                depth += 1
            elif t.text in (")", "]"):
                depth -= 1
            elif depth == 0 and (t.text in _NON_ATOMIC or t.text == "!"):
                atomic = False
                break
        if not atomic:
            continue
        expr_start, expr_end = inner[0].start, inner[-1].end
        cond = text[expr_start:expr_end]
        if ":" in cond.replace("::", ""):
            continue
        for label, after in (("TRUE", "false"), ("FALSE", "true")):
            add(CppMutant("COR", cond, label, class_name, func.qualified_signature,
                          line_no, cond, after, expr_start, expr_end, after))


def _int_value(literal: str) -> Optional[float]:
    """Valor de un literal numerico C/C++ (decimal, hex, octal, binario,
    float, con sufijos y separadores ')."""
    v = literal.replace("'", "")
    if not re.match(r"^0[xX]", v):
        v = v.rstrip("fF")
    v = re.sub(r"([uU]?[lL]{0,2}[uU]?|[zZ])$", "", v) or v
    try:
        return float(int(v, 0))
    except ValueError:
        pass
    if re.fullmatch(r"0[0-7]+", v):
        return float(int(v, 8))
    try:
        return float(v)
    except ValueError:
        return None


def _lvr_one(literal: str) -> str:
    """El 1 del mismo tipo que `literal`: 0u -> 1u, 0.0f -> 1.0f, 0 -> 1."""
    is_hex = bool(re.match(r"^0[xX]", literal))
    is_float = not is_hex and re.search(r"[.eE]", literal)
    suffix = re.search(r"[uUlL]*$" if is_hex else r"[uUlLfF]*$", literal).group(0)
    if is_float:
        return "1.0" + suffix.replace("u", "").replace("U", "")
    return "1" + suffix.replace("f", "").replace("F", "")


def _gen_lvr(text, op_mask, tokens, func, class_name, line_no, add):
    sig = func.qualified_signature
    for idx, tok in enumerate(tokens):
        t = tok.text
        if op_mask[tok.start:tok.end] != t:
            continue
        if t == "true":
            add(CppMutant("LVR", "TRUE", "FALSE", class_name, sig,
                          line_no, "true", "false", tok.start, tok.end, "false"))
        elif t == "false":
            add(CppMutant("LVR", "FALSE", "TRUE", class_name, sig,
                          line_no, "false", "true", tok.start, tok.end, "true"))
        elif re.fullmatch(r"\d[\w.']*", t):
            # evita mutar dimensiones de arrays o etiquetas case
            prev = tokens[idx - 1].text if idx > 0 else ""
            neg = prev == "-" and _is_unary_context(tokens, idx - 1)
            before_prev = tokens[idx - 2].text if idx > 1 else ""
            if prev in ("case", "[") or (neg and before_prev in ("case", "[")):
                continue
            num = _int_value(t)
            if num is None or (neg and num == 0):
                continue   # -0: sin variante util (y evita generar --1)
            if neg and num != 0:
                # literal negativo -x: el span incluye el '-'
                start = tokens[idx - 1].start
                before = text[start:tok.end]
                add(CppMutant("LVR", "NEG", "0", class_name, sig,
                              line_no, before, "0", start, tok.end, "0"))
                add(CppMutant("LVR", "NEG", "POS", class_name, sig,
                              line_no, before, t, start, tok.end, t))
            elif num == 0:
                one = _lvr_one(t)
                add(CppMutant("LVR", "0", "POS", class_name, sig,
                              line_no, t, one, tok.start, tok.end, one))
                add(CppMutant("LVR", "0", "NEG", class_name, sig,
                              line_no, t, "-" + one, tok.start, tok.end, "-" + one))
            else:
                add(CppMutant("LVR", "POS", "0", class_name, sig,
                              line_no, t, "0", tok.start, tok.end, "0"))
                add(CppMutant("LVR", "POS", "NEG", class_name, sig,
                              line_no, t, "-" + t, tok.start, tok.end, "-" + t))


def _gen_std(text, op_mask, tokens, func, class_name, line_no, l_start, l_end, add):
    stripped_masked = op_mask[l_start:l_end].strip()
    if not stripped_masked or _STD_FORBIDDEN.search(stripped_masked):
        return
    kind = None
    if _STD_CALL_RE.match(stripped_masked):
        kind = "<CALL>"
    elif _STD_ASSIGN_RE.match(stripped_masked):
        kind = "<ASSIGN>"
    else:
        inc = _STD_INC_RE.match(stripped_masked)
        if inc:
            kind = "<INC>" if (inc.group(1) or inc.group(2)) == "++" else "<DEC>"
    if kind is None:
        return
    code_tokens = [t for t in tokens]
    if not code_tokens or code_tokens[-1].text != ";":
        return
    stmt_start = code_tokens[0].start
    stmt_end = code_tokens[-1].start  # conserva el ';'
    before = " ".join(text[stmt_start:stmt_end].split())
    add(CppMutant("STD", kind, "<NO-OP>", class_name, func.qualified_signature,
                  line_no, before, "<NO-OP>", stmt_start, stmt_end, ""))
