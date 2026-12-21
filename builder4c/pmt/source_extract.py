"""Extraccion de metodos/funciones desde codigo fuente Java o C++.

Reproduce el formato de codigo del dataset Java de referencia:
  - lineas del metodo sin indentacion (strip por linea)
  - desde la linea de la firma hasta la ultima linea de contenido
    (la llave de cierre final NO se incluye)

Tambien implementa el tokenizador "PMT" usado en las columnas
BeforePMT/AfterPMT: tokens separados por ", " con coma final,
p.ej.  c == '\\n'  ->  "c, ==, '\\n',"
"""

import re
from dataclasses import dataclass
from functools import lru_cache
from typing import Dict, List, Optional, Tuple

# Cadenas/comentarios se enmascaran para que llaves u operadores dentro de
# literales no confundan al analizador. Java y C++ comparten esta sintaxis.
_MASK_CHAR = " "

# palabras clave que descartan al "nombre" pegado a la lista de parametros
_NOT_FUNCTION_NAMES = {"if", "for", "while", "switch", "catch", "return",
                       "sizeof", "do", "else", "new", "delete", "throw",
                       "synchronized", "assert", "case"}
# lo unico admisible entre el ')' final de los parametros y la '{':
# cualificadores C++/Java (const, noexcept, override, throws X, tipo de
# retorno trailing, lista de inicializacion de constructor...)
_HEADER_TAIL_RE = re.compile(
    r"\s*(const|noexcept(\s*\([^)]*\))?|override|final|mutable"
    r"|->\s*[\w:<>&,*\s]+|throws\s+[\w.,\s<>]+|:[^{;]*|\s)*$"
)


def mask_comments_and_strings(text: str, keep_strings: bool = False) -> str:
    """Devuelve una copia de `text` con comentarios (y, salvo `keep_strings`,
    literales de cadena/caracter) sustituidos por espacios; se conservan los
    saltos de linea y por tanto los offsets y numeros de linea."""
    out = list(text)
    i, n = 0, len(text)
    state = "code"  # code | line_comment | block_comment | string | char
    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if state == "code":
            if ch == "/" and nxt == "/":
                state = "line_comment"
                out[i] = out[i + 1] = _MASK_CHAR
                i += 2
                continue
            if ch == "/" and nxt == "*":
                state = "block_comment"
                out[i] = out[i + 1] = _MASK_CHAR
                i += 2
                continue
            if ch == '"':
                # C++11 raw string: R"delim( ... )delim" (con prefijos u8R, LR...)
                if i > 0 and text[i - 1] == "R" and \
                        (i < 2 or not (text[i - 2].isalnum() or text[i - 2] == "_")
                         or text[i - 3:i - 1] in ("u8",) or text[i - 2] in "uUL"):
                    open_paren = text.find("(", i + 1, i + 18)
                    delim = text[i + 1:open_paren] if open_paren != -1 else None
                    if delim is not None and re.fullmatch(r'[^\s()\\"]*', delim):
                        close = text.find(")" + delim + '"', open_paren + 1)
                        if close != -1:
                            end = close + len(delim) + 2
                            if not keep_strings:
                                for k in range(i + 1, end - 1):
                                    if text[k] != "\n":
                                        out[k] = _MASK_CHAR
                            i = end
                            continue
                state = "string"
                i += 1
                continue
            if ch == "'":
                # C++14 separador de digitos: 1'000'000, 0xFF'FF, 0b1010'0101
                j = i - 1
                while j >= 0 and (text[j].isalnum() or text[j] in "'."):
                    j -= 1
                if j + 1 < i and text[j + 1].isdigit() and nxt.isalnum():
                    i += 1
                    continue
                state = "char"
                i += 1
                continue
            i += 1
        elif state == "line_comment":
            if ch == "\n":
                state = "code"
            else:
                out[i] = _MASK_CHAR
            i += 1
        elif state == "block_comment":
            if ch == "*" and nxt == "/":
                out[i] = out[i + 1] = _MASK_CHAR
                state = "code"
                i += 2
                continue
            if ch != "\n":
                out[i] = _MASK_CHAR
            i += 1
        else:  # string o char
            quote = '"' if state == "string" else "'"
            if ch == "\\":
                if not keep_strings:
                    out[i] = _MASK_CHAR
                    if i + 1 < n and text[i + 1] != "\n":
                        out[i + 1] = _MASK_CHAR
                i += 2
                continue
            if ch == quote:
                state = "code"
            elif ch != "\n" and not keep_strings:
                out[i] = _MASK_CHAR
            i += 1
    return "".join(out)


@dataclass
class FunctionBlock:
    name: str
    signature: str        # nombre(tipos) normalizado, p.ej. gcd(int,int)
    header_line: int      # linea (1-based) donde empieza la firma
    open_brace_line: int  # linea de la llave de apertura
    close_brace_line: int # linea de la llave de cierre
    body_start_off: int   # offset del caracter tras la llave de apertura
    body_end_off: int     # offset de la llave de cierre
    # firma con la clase a la que pertenece el metodo (C++): el calificador
    # escrito en la cabecera (X::f) o, si se define dentro del cuerpo de la
    # clase, la cadena de clases que lo contienen. Igual a `signature` si no
    # hay clase.
    qualified_signature: str = ""


# palabras que forman parte de un tipo y nunca son el nombre del parametro
_TYPE_WORDS = {"char", "short", "int", "long", "float", "double", "bool",
               "void", "signed", "unsigned", "const", "volatile", "struct",
               "union", "enum", "class", "typename", "auto", "wchar_t",
               "char8_t", "char16_t", "char32_t", "size_t"}


def _normalize_type(p: str) -> str:
    """Un espacio entre palabras y ninguno junto a la puntuacion:
    'const struct aws_hash_table *' -> 'const struct aws_hash_table*'."""
    p = " ".join(p.split())
    return re.sub(r"\s*(::|[*&,<>()\[\]])\s*", r"\1", p)


def _normalize_params(params: str) -> str:
    """'const std::string& s, int n' -> 'const std::string&,int'.
    Conserva un espacio entre las palabras de un tipo (unsigned char,
    const struct x*) para no fusionarlas."""
    params = params.strip()
    if not params or params == "void":
        return ""
    parts = []
    depth = 0
    current = ""
    for ch in params:
        if ch in "<([":
            depth += 1
        elif ch in ">)]":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append(current)
            current = ""
        else:
            current += ch
    parts.append(current)
    types = []
    for p in parts:
        p = " ".join(p.split())
        # quita el valor por defecto y el nombre del parametro (ultimo
        # identificador, conservando los [] de un array)
        p = p.split("=")[0].strip()
        m = re.match(r"^(.*?)\b([A-Za-z_]\w*)\s*((?:\[[^\]]*\]\s*)*)$", p)
        if m and m.group(1).strip() and m.group(2) not in _TYPE_WORDS \
                and not m.group(1).rstrip().endswith(("::", "<", ".")):
            p = m.group(1).strip() + m.group(3).replace(" ", "")
        types.append(_normalize_type(p))
    return ",".join(types)


# cuerpo de una clase/struct/union con nombre (C++ y Java): sus metodos
# llevan esa clase como calificador
_CLASS_HEADER_RE = re.compile(
    r"\b(?:class|struct|union|interface)\s+(?:[A-Za-z_]\w*\s+)*?([A-Za-z_]\w*)\s*"
    r"(?:<[^{;]*>)?\s*(?:final\s*)?"
    r"(?::[^{;]*|\s+(?:extends|implements)\s[^{;]*)?$")
# clase anonima de Java: new Tipo<..>(args) {
_ANON_CLASS_RE = re.compile(r"\bnew\s+[\w.$<>?,\s\[\]]+\([^;{}]*\)\s*$")


def _specialization_args(header_masked: str, cm: "re.Match") -> str:
    """`<float>` de una especializacion de plantilla C++
    (`template <> struct cache_accessor<float> {`), normalizada sin espacios
    junto a la puntuacion; '' si no la hay. Sin ella las especializaciones
    de una misma plantilla darian el mismo calificador a metodos distintos
    (los definidos fuera de la clase ya lo llevan: `cache_accessor<float>::f`).
    Solo con `template` en la cabecera: en Java `class Foo<T>` es la
    declaracion generica, no una especializacion."""
    if not re.search(r"\btemplate\b", header_masked[:cm.start(1)]):
        return ""
    rest = header_masked[cm.end(1):]
    i = len(rest) - len(rest.lstrip())
    if i >= len(rest) or rest[i] != "<":
        return ""
    depth = 0
    for j in range(i, len(rest)):
        if rest[j] == "<":
            depth += 1
        elif rest[j] == ">":
            depth -= 1
            if depth == 0:
                args = " ".join(rest[i:j + 1].split())
                return re.sub(r"\s*([<>,*&()\[\]])\s*", r"\1", args)
    return ""


def _ctor_init_colon(header_masked: str) -> Optional[int]:
    """Posicion del ':' que abre la lista de inicializacion de un
    constructor (`X::X(int a) : m_a(a), m_b{} {`), o None. Es el primer ':'
    suelto (no '::') fuera de parentesis que sigue al ')' de los parametros
    (con un `noexcept` opcional de por medio)."""
    depth = 0
    n = len(header_masked)
    for i, c in enumerate(header_masked):
        if c in "([":
            depth += 1
        elif c in ")]":
            depth = max(0, depth - 1)
        elif c == ":" and depth == 0:
            if (i + 1 < n and header_masked[i + 1] == ":") or \
                    (i > 0 and header_masked[i - 1] == ":"):
                continue
            if re.search(r"\)\s*(?:noexcept\s*)?$", header_masked[:i]):
                return i
    return None


def _is_member_brace_init(header_masked: str) -> bool:
    """`{` de un miembro inicializado con llaves dentro de la lista de
    inicializacion (`: m_a{1}, m_b{ x } {`): lo que hay tras el ':' termina
    en el nombre del miembro (o en su `<...>`), no en un ')' o '}'."""
    cut = _ctor_init_colon(header_masked)
    return cut is not None and bool(
        re.search(r"[\w>]\s*$", header_masked[cut + 1:]))


_COND_DIRECTIVE_RE = re.compile(r"[ \t]*#[ \t]*(ifdef|ifndef|if|elif|else|endif)\b")


def _conditional_directives(masked: str) -> Dict[int, str]:
    """{offset de inicio de linea: 'if' | 'else' | 'endif'} para las
    directivas condicionales del preprocesador (`#elif` cuenta como 'else')."""
    out: Dict[int, str] = {}
    off = 0
    for line in masked.split("\n"):
        m = _COND_DIRECTIVE_RE.match(line)
        if m:
            kind = m.group(1)
            out[off] = ("if" if kind.startswith("if") else
                        "endif" if kind == "endif" else "else")
        off += len(line) + 1
    return out


def _mask_line_continuations(masked: str) -> str:
    """Quita la `\\` final de las lineas de codigo que no son directivas del
    preprocesador: una firma partida como `static void f(void *arg)\\` seguida
    de `{` en la linea siguiente es una funcion normal. En las directivas
    (`#define` de varias lineas) la `\\` se conserva."""
    lines = masked.split("\n")
    in_directive = False
    for k, line in enumerate(lines):
        stripped = line.rstrip()
        starts_directive = line.lstrip().startswith("#")
        continues = stripped.endswith("\\")
        if continues and not (in_directive or starts_directive):
            cut = len(stripped) - 1
            lines[k] = line[:cut] + " " + line[cut + 1:]
        in_directive = continues and (in_directive or starts_directive)
    return "\n".join(lines)


def find_functions(text: str) -> List[FunctionBlock]:
    """Funciones de `text` (ver _find_functions). En cache: al construir el
    dataset se pregunta por el mismo fichero una vez por mutante."""
    return list(_find_functions(text))


@lru_cache(maxsize=32)
def _find_functions(text: str) -> List[FunctionBlock]:
    """Localiza bloques de funcion/metodo mediante emparejado de llaves sobre
    el texto enmascarado. Heuristica valida para Java y C++ convencional.

    Cada llave abierta es una funcion, el cuerpo de una clase o un bloque.
    Una cabecera `IDENT(args) {` dentro del cuerpo de una funcion (sin una
    clase local de por medio) no es una funcion sino un bloque: p.ej. las
    macros de iteracion de C `LY_ARRAY_FOR(arr, i) {`."""
    masked = _mask_line_continuations(mask_comments_and_strings(text))
    line_of = _line_index(text)
    directives = _conditional_directives(masked)
    # pila de #if: [parentesis abiertos al entrar, al acabar la 1.a rama
    # (-1 mientras no haya #else)]
    cond_stack: List[List[int]] = []

    functions: List[FunctionBlock] = []
    # pila de llaves abiertas: (offset, tipo, nombre de clase, funcion)
    stack: List[Tuple[int, str, Optional[str], Optional[FunctionBlock]]] = []
    # offset del ultimo delimitador que cierra una "cabecera" potencial
    last_boundary = 0
    depth_paren = 0

    def inside_function() -> bool:
        for _off, kind, _cls, _fn in reversed(stack):
            if kind == "block":
                continue
            return kind == "function"
        return False

    for i, ch in enumerate(masked):
        directive = directives.get(i)
        if directive is not None:
            # ramas de un #if con parentesis desequilibrados, como
            #   #ifdef X / if (a && / #else / if ( / #endif / b) {
            # cada rama empieza con los parentesis que habia en el #if y,
            # tras el #endif, quedan los de la primera rama
            if directive == "if":
                cond_stack.append([depth_paren, -1])
            elif directive == "else" and cond_stack:
                if cond_stack[-1][1] == -1:
                    cond_stack[-1][1] = depth_paren
                depth_paren = cond_stack[-1][0]
            elif directive == "endif" and cond_stack:
                first = cond_stack.pop()[1]
                if first != -1:
                    depth_paren = first
        if ch == "(":
            depth_paren += 1
        elif ch == ")":
            depth_paren = max(0, depth_paren - 1)
        elif ch == ";" and depth_paren == 0:
            last_boundary = i + 1
        elif ch == "{" and depth_paren == 0:
            header = text[last_boundary:i]
            header_masked = masked[last_boundary:i]
            # llaves de un miembro en la lista de inicializacion de un
            # constructor: forman parte de la cabecera, no son un bloque
            if (stack and stack[-1][1] == "init") or (
                    not inside_function() and _is_member_brace_init(header_masked)):
                stack.append((i, "init", None, None))
                continue
            kind, cls_name, block = "block", None, None
            if _ANON_CLASS_RE.search(header_masked):
                kind = "class"
            else:
                fn = None if inside_function() else \
                    _parse_function_header(header, header_masked)
                if fn is not None:
                    name, sig, rel_off, qualifier = fn
                    if not qualifier:
                        qualifier = "::".join(c for _o, k, c, _f in stack
                                              if k == "class" and c)
                    block = FunctionBlock(
                        name=name,
                        signature=sig,
                        header_line=line_of[last_boundary + rel_off],
                        open_brace_line=line_of[i],
                        close_brace_line=-1,       # se rellena al cerrar
                        body_start_off=i + 1,
                        body_end_off=-1,
                        qualified_signature=f"{qualifier}::{sig}" if qualifier else sig,
                    )
                    functions.append(block)
                    kind = "function"
                else:
                    cm = _CLASS_HEADER_RE.search(header_masked)
                    if cm:
                        kind, cls_name = "class", cm.group(1) + \
                            _specialization_args(header_masked, cm)
            stack.append((i, kind, cls_name, block))
            last_boundary = i + 1
        elif ch == "}" and depth_paren == 0:
            if stack:
                _off, _kind, _cls, block = stack.pop()
                if _kind == "init":
                    continue
                if block is not None:
                    block.close_brace_line = line_of[i]
                    block.body_end_off = i
            last_boundary = i + 1

    return [f for f in functions if f.body_end_off != -1]


def _parse_function_header(header: str, header_masked: str
                           ) -> Optional[Tuple[str, str, int, str]]:
    """Si `header` termina con la firma de una funcion devuelve
    (nombre, firma_normalizada, offset_relativo_del_inicio, calificador),
    donde calificador es la parte `A::B` de `A::B::f(` (vacio si no hay).

    Se ancla desde el final: el ultimo `)` de la cabecera debe cerrar la
    lista de parametros (solo cualificadores despues) y justo antes del `(`
    correspondiente debe haber un identificador que no sea palabra clave de
    control. Asi la cabecera puede arrastrar restos previos (macros,
    `while (0)` de un do-while, etc.) sin invalidar la deteccion."""
    if "(" not in header_masked:
        return None
    # constructor con lista de inicializacion: la firma acaba antes del ':'
    cut = _ctor_init_colon(header_masked)
    if cut is not None:
        header, header_masked = header[:cut], header_masked[:cut]
    close_idx = header_masked.rfind(")")
    if close_idx == -1:
        return None
    if not _HEADER_TAIL_RE.fullmatch(header_masked[close_idx + 1:]):
        return None
    # empareja el '(' que abre la lista de parametros
    depth = 0
    open_idx = -1
    for i in range(close_idx, -1, -1):
        c = header_masked[i]
        if c == ")":
            depth += 1
        elif c == "(":
            depth -= 1
            if depth == 0:
                open_idx = i
                break
    if open_idx <= 0:
        return None
    m = re.search(r"([~A-Za-z_][\w:~<>]*)\s*$", header_masked[:open_idx])
    if not m:
        return None
    full = m.group(1).lstrip(":")
    name = full.split("::")[-1]
    if name in _NOT_FUNCTION_NAMES:
        return None
    qualifier = full.rpartition("::")[0] if "::" in full else ""
    params = header[open_idx + 1:close_idx]
    signature = f"{name}({_normalize_params(params)})"
    # la firma empieza en la linea donde aparece el nombre de la funcion
    # (evita arrastrar includes o codigo previo dentro de la cabecera)
    rel_off = header.rfind("\n", 0, m.start(1)) + 1
    rel_off += len(header[rel_off:]) - len(header[rel_off:].lstrip())
    return name, signature, rel_off, qualifier


def _line_index(text: str) -> List[int]:
    """Para cada offset de caracter, su numero de linea 1-based."""
    lines = []
    current = 1
    for ch in text:
        lines.append(current)
        if ch == "\n":
            current += 1
    lines.append(current)
    return lines


@dataclass
class ExtractedMethod:
    start_line: int   # linea de la firma (1-based)
    end_line: int     # ultima linea de contenido incluida (sin la llave final)
    lines: List[str]  # lineas sin indentacion


def _content_end_line(text_lines: List[str], func: FunctionBlock) -> int:
    """Ultima linea con contenido antes de la llave de cierre. Si la llave de
    cierre comparte linea con codigo, esa misma linea es contenido."""
    close = func.close_brace_line
    close_text = text_lines[close - 1].strip()
    if close_text and close_text != "}" and not re.fullmatch(r"}\s*;?", close_text):
        return close
    return max(func.header_line, close - 1)


def extract_enclosing_method(text: str, line_no: int) -> Optional[ExtractedMethod]:
    """Extrae el metodo/funcion que contiene `line_no` (1-based)."""
    candidates = [
        f for f in find_functions(text)
        if f.header_line <= line_no <= f.close_brace_line
    ]
    if not candidates:
        return None
    # el bloque mas interno (el de menor tamano) que contiene la linea
    func = min(candidates, key=lambda f: f.close_brace_line - f.header_line)
    return _extract(text, func)


def extract_named_method(text: str, name: str) -> Optional[ExtractedMethod]:
    """Extrae la primera funcion cuyo nombre es exactamente `name`."""
    for func in find_functions(text):
        if func.name == name:
            return _extract(text, func)
    return None


def _extract(text: str, func: FunctionBlock) -> ExtractedMethod:
    text_lines = text.splitlines()
    end = _content_end_line(text_lines, func)
    lines = [l.strip() for l in text_lines[func.header_line - 1:end]]
    return ExtractedMethod(start_line=func.header_line, end_line=end, lines=lines)


# ──────────────────────────── Tokenizador PMT ────────────────────────────

_PMT_TOKEN_RE = re.compile(
    r"""
      '(?:\\.|[^'\\])*'            # literal de caracter
    | "(?:\\.|[^"\\])*"            # literal de cadena
    | \d(?:[\w.]|[eE][+-])*        # numero (int/float/hex/sufijos)
    | [A-Za-z_]\w*                 # identificador / palabra clave
    | <<=|>>=|->\*|\.\.\.|::|->|\+\+|--|<<|>>|<=|>=|==|!=|&&|\|\||\+=|-=|\*=|/=|%=|&=|\|=|\^=
    | \S                           # cualquier otro simbolo suelto
    """,
    re.VERBOSE,
)


def pmt_tokens(expr: str) -> str:
    """Tokeniza una expresion al formato de las columnas BeforePMT/AfterPMT."""
    tokens = _PMT_TOKEN_RE.findall(expr)
    if not tokens:
        return ""
    return ", ".join(tokens) + ","
