# Dataset PMT C/C++: cómo se generó y en qué difiere del de Java

Este documento describe el dataset de *Predictive Mutation Testing* de
`dataset_versions/`: 14 versiones de tres proyectos C/C++ reales con el mismo
esquema que los datasets Java generados con
[Major](https://mutation-testing.org/) (`<Proyecto>_<versión>_results.csv`, 19
columnas, y `_test_map.csv`). Recoge las decisiones tomadas para generarlo y
todas las diferencias con el dataset Java, para poder interpretar resultados
obtenidos con él.

**Total: 14 versiones, 51.246 mutantes (30.227 KILLED / 21.019 SURVIVED) y
6.461 tests, todos con su código enlazado.** Las 14 versiones pasan la
verificación estática y la reejecución (`dataset_versions/verification.md`).

Operadores: ROR 11.543, STD 11.827, LVR 10.794, COR 9.689 (3.610 sobre la
condición simple de un `if`/`while` y 1.033 que sustituyen una condición
compuesta entera, `&& → FALSE` y `|| → TRUE`), AOR 7.393. Tipos de muerte: FAIL 26.581, EXC
2.605, TIME 1.041.

## 1. Versiones y commits

Cada versión es un commit fijo, registrado en `projects_v1/<p>/versions.json` y
en el `meta.json` de la propia versión (`commit`, `version_label`,
`version_date`). Las versiones de un proyecto están separadas en el tiempo,
para el escenario *cross-version* (entrenar con versiones anteriores y probar
en una posterior); los tres proyectos permiten además el escenario
*cross-project*.

| Proyecto | Versión | Qué es | Fecha | Commit | Ficheros mutados | Candidatos | No compilan | Fuera de presupuesto | Relacionales sobre `NULL` | Mutantes | KILLED | SURVIVED | Tests |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| CESNET/libyang (C) | `libyang_8` | Defects4C bug 8 (commit_after) | 2021-05-25 | `350a6bf69e03` | 17 | 5.985 | 1.623 | 5 | 0 | 4.357 | 2.613 | 1.744 | 363 |
| CESNET/libyang (C) | `libyang_10` | Defects4C bug 10 (commit_after) | 2022-01-24 | `f128972045a5` | 17 | 7.008 | 1.893 | 5 | 0 | 5.110 | 3.011 | 2.099 | 403 |
| CESNET/libyang (C) | `libyang_13` | Defects4C bug 13 (commit_after) | 2022-05-10 | `140ede9c075c` | 17 | 7.138 | 1.939 | 5 | 0 | 5.194 | 3.088 | 2.106 | 412 |
| CESNET/libyang (C) | `libyang_15` | Defects4C bug 15 (commit_after) | 2022-12-20 | `ea0f96cf45de` | 17 | 7.225 | 1.956 | 5 | 0 | 5.264 | 3.147 | 2.117 | 412 |
| awslabs/aws-c-common (C) | `aws-c-common_1` | v0.9.0 | 2023-07-18 | `5c736d5c39a7` | 14 | 6.290 | 1.979 | 0 | 88 | 4.223 | 2.492 | 1.731 | 428 |
| awslabs/aws-c-common (C) | `aws-c-common_2` | v0.10.0 | 2024-10-23 | `f41b772f0de9` | 15 | 6.477 | 2.318 | 1 | 90 | 4.068 | 2.400 | 1.668 | 448 |
| awslabs/aws-c-common (C) | `aws-c-common_3` | v0.12.0 | 2025-03-13 | `7fb0071ab881` | 15 | 6.493 | 2.318 | 0 | 94 | 4.081 | 2.395 | 1.686 | 451 |
| awslabs/aws-c-common (C) | `aws-c-common_4` | `main` del 2025-10-28 | 2025-10-28 | `192ab0d6ce3b` | 15 | 6.523 | 2.330 | 0 | 94 | 4.099 | 2.404 | 1.695 | 463 |
| awslabs/aws-c-common (C) | `aws-c-common_5` | v1.0.0 | 2026-08-25 | `3d274e1af954` | 15 | 7.120 | 2.395 | 0 | 92 | 4.633 | 2.729 | 1.904 | 498 |
| catchorg/Catch2 (C++) | `Catch2_1` | v3.1.0 | 2022-07-17 | `97c48e0c343d` | 17 | 2.482 | 616 | 0 | 0 | 1.866 | 1.098 | 768 | 432 |
| catchorg/Catch2 (C++) | `Catch2_2` | v3.4.0 | 2023-07-13 | `6e79e682b726` | 17 | 2.470 | 622 | 0 | 0 | 1.848 | 1.102 | 746 | 467 |
| catchorg/Catch2 (C++) | `Catch2_3` | v3.7.0 | 2024-08-14 | `31588bb4f56b` | 18 | 2.788 | 712 | 0 | 0 | 2.076 | 1.190 | 886 | 537 |
| catchorg/Catch2 (C++) | `Catch2_4` | v3.10.0 | 2025-08-25 | `25319fd3047c` | 18 | 2.816 | 712 | 1 | 0 | 2.103 | 1.208 | 895 | 550 |
| catchorg/Catch2 (C++) | `Catch2_5` | `devel` del 2026-09-14 | 2026-09-14 | `02f8b5593a15` | 18 | 3.086 | 761 | 1 | 0 | 2.324 | 1.350 | 974 | 597 |
| **Total** | | | | | | **73.901** | **22.174** | **23** | **458** | **51.246** | **30.227** | **21.019** | **6.461** |

`Candidatos` son los mutantes generados en líneas cubiertas;
`Mutantes = Candidatos − No compilan − Fuera de presupuesto − Relacionales
sobre NULL` (ver la sección 2).

- **libyang** (C): el id es el número de bug de Defects4C (lista ordenada por
  fecha) y el commit es su `commit_after`, el que arregla el bug. Se usan los
  bugs 8, 10, 13 y 15, los cuatro más espaciados de los que funcionan. Los
  anteriores no sirven: del 1 al 5 son libyang 1.x o el primer libyang 2, sin
  los ficheros mutados ni la suite `tests/utests`, y en el 6 solo existen 5
  de los 17 ficheros mutados.
- **aws-c-common** (C): Defects4C solo tiene un bug, de 2018, en el que faltan
  la mitad de los ficheros; se usan releases separadas en el tiempo, con id
  correlativo por fecha.
- **Catch2** (C++): no está en Defects4C; releases de Catch2 v3 (v2 es otra
  base de código), con id correlativo por fecha.
- En cada proyecto se mutan **los mismos ficheros** en todas las versiones
  (`sources` de `pmt_overrides.json`); los que todavía no existen en un commit
  se omiten en esa versión (aws-c-common v0.9.0 no tiene `source/cbor.c`;
  Catch2 v3.1.0 y v3.4.0 no tienen `catch_reporter_json.cpp`).

## 2. Generación de mutantes

1. **Candidatos**: los operadores se aplican a todas las expresiones y
   sentencias de las funciones de los ficheros mutados que están en **líneas
   cubiertas** por algún test (los mutantes no cubiertos no generan fila,
   igual que en el dataset Java).
2. **Sin muestreo**: se procesan todos los candidatos y todas las variantes de
   cada punto mutado, como hace Major (`max_mutants: 0`).
3. **Compilación**: cada mutante se compila; los que no compilan se descartan,
   el equivalente a que Major solo genera mutantes bien tipados. El número de
   descartados está en `meta.json` (`discarded_no_compile`).
4. **Presupuesto**: si los tests de un mutante no terminan en 600 s, el
   mutante se descarta entero (`discarded_budget`) para no dejar filas con la
   matriz de tests incompleta. Si una versión agotara su tope de 12 h quedaría
   marcada como parcial (`partial` en `meta.json`) y su verificación fallaría;
   en este dataset no ocurre en ninguna versión.
5. **Comparaciones con `NULL`**: Major muta `x == null` solo a `false` (y
   `x != null` a `true`), porque `<`, `<=`, `>`, `>=` no tipan con
   referencias. Al no resolver tipos, el generador producía también
   `p <= NULL`, que en C compila; ahora aplica la misma regla que Major
   cuando un operando es `NULL`, `nullptr` o `(void *)0`. Este dataset se
   generó antes del cambio y esos 458 mutantes (todos de aws-c-common) se
   quitaron de las salidas, con todas sus filas en el raw
   (`discarded_null_relational` en `meta.json`); cada mutante es
   independiente, así que el resto no cambia.

Operadores y variantes, con los mismos nombres y etiquetas que el
`mutants.log` de Major:

| Operador | Qué muta | Variantes (`from → to`) |
|---|---|---|
| ROR | `== != < <= > >=` | las tres de Major por operador, p. ej. `== → <=, >=, FALSE`; en una comparación con `NULL`/`nullptr` solo `== → FALSE` y `!= → TRUE` |
| AOR | `+ - * / %` binarios | cada uno por los otros cuatro |
| COR | `&&`, `\|\|` | `&& → ==, LHS, RHS, FALSE`; `\|\| → !=, LHS, RHS, TRUE` (`a \|\| b → a != (b)`) |
| COR | condición simple de un `if`/`while` (`x`, `f(c)`, `p->ok`, también tras `!`) | `→ TRUE, FALSE` |
| LVR | literales | `true ↔ false`; `0 → POS, NEG`; `POS → 0, NEG`; `NEG → 0, POS` |
| STD | sentencias de una línea | `<CALL>`, `<ASSIGN>`, `<INC>`, `<DEC>` `→ <NO-OP>` |

Diferencias con Major:

- Los mutantes se generan **sobre el texto** del fuente, sin resolver tipos:
  `from`/`to` no llevan el descriptor de tipos de Major (`==(int,int)` en Java,
  `==` aquí). En la condición simple de COR, `from` es el texto de la
  condición, como en Major.
- En la condición simple de COR se mantiene la convención de etiquetas del
  `mutants.log` de Major: `to=TRUE` acompaña a `After=false` y `to=FALSE` a
  `After=true`, con o sin `!` delante. El código que se ejecuta es siempre el
  de `After`.
- LVR conserva el tipo del literal (`0u → 1u`, `0.0f → 1.0f, -1.0f`); el
  literal negativo `-3` se trata como un único literal NEG (`→ 0` y `→ 3`).
- `<DEC>` (borrado de `x--;`) no aparece en el dataset Java de referencia,
  que solo tiene incrementos; se etiqueta por simetría con `<INC>`.
- `Before`/`After` son el texto exacto de la línea (mismo espaciado que
  `Body`); en ROR/AOR solo cambia el operador.

## 3. Equivalencias de formato con el dataset Java

Los CSV de cada versión tienen exactamente las columnas del dataset Java; las
reglas del esquema se validaron contra un dataset Java real (coincidencia del
100 % en todas las columnas derivables de sus 194 filas). Lo que cambia es
cómo se rellenan algunos campos en C/C++:

| Campo | Java (Major) | C/C++ |
|---|---|---|
| `Class` | clase (`org.apache.commons.csv.CSVFormat`) | ruta del fichero mutado sin extensión, con puntos (`source/hash_table.c` → `source.hash_table`) |
| `Method` | `nombre(tipos)` (`withDelimiter(char)`) | igual, con los tipos normalizados (`aws_hash_table_eq(const struct aws_hash_table*,...)`, `hexEscapeChar(std::ostream&,unsigned char)`) y, en C++, la clase del método (`TrackerBase::isComplete()`, `TestSpec::Filter::matches(TestCaseInfo const&)`) |
| Nombre de test (`TestMethod`, `Tests`...) | `paquete.ClaseTest.metodo` | `<fichero del test>.<caso>`: `tests.hash_table_test.test_hash_table_eq`, `tests.utests.schema.test_schema_stmts.test_identity`; la parte de caso no lleva puntos y el último `.` separa siempre clase y caso |
| `SrcMethodKey`, `MutSrcLineNo`, `SrcLines` | método completo | función completa (desde la línea de su nombre, sin la llave final); un bloque abierto por una macro dentro de una función (`LY_ARRAY_FOR(...) {`) no se toma como función; en un constructor con lista de inicialización (`X::X(int a) : m_a(a), m_b{} {`) la función empieza en la firma del constructor |
| `TestMethodCode` | el método de test | el código del caso con la granularidad más fina disponible (ver abajo) |
| `MatchingIdx` | vacío | vacío |

Cómo se ejecuta y de dónde sale cada test:

- Un test es una entrada de CTest o, cuando una entrada ejecuta un binario con
  muchos casos, cada uno de esos casos. En `raw/testMap.csv` se guarda el
  nombre con el que se ejecuta (`ctest.<proyecto>[<test ctest>/<caso>]`) y en
  `*_test_sources.csv` la columna `CtestId`.
- `*_test_sources.csv` da para cada test el fichero, la línea, la función, la
  granularidad, la estrategia de enlace, el comando y una URL permanente a esa
  línea en el commit.

| Granularidad | `TestMethodCode` |
|---|---|
| `function` | la función del caso: `AWS_TEST_CASE`, `UTEST` de cmocka (también cuando el `main()` que la registra está en otro fichero), `TEST_CASE` de Catch2, función de un `REGISTER_TEST_CASE` |
| `section` | el `TEST_CASE` sin las `SECTION` que ese test no ejecuta (Catch2 `-c <sección>`) |
| `macro` | la invocación de la macro que genera el test, su `#define` expandido y las funciones que recibe |
| `ctest` | la definición del test en CMake (`add_test`, `set_tests_properties` y el comando resuelto): tests de CLI de Catch2 que no ejecutan ningún caso |
| `file` | el fichero completo, cuando el test ejecuta un fichero entero (scripts, fuzzers) |

Otros ficheros:

- `raw/` contiene la salida estilo Major (`mutants.log`, `testMap.csv`,
  `covMap.csv`, `killMap.csv`, `kill.csv`, `summary.csv`) más `test_sources.csv`,
  `ctest_tests.json`, `mutant_locations.csv`, `test_timeouts.csv`, `meta.json` y
  `mutation.log`. `mutants.log` conserva los `::` de C++ en la localización.
  `from`/`to` no pueden contener `:`, que es el separador de campos: un `::`
  en el texto de una condición COR se escribe `.` (`std.getline( f, line )`),
  como un paquete Java; `Before` conserva el texto original.
- `mutant_locations.csv` da la posición exacta de cada mutante; `StartOff` y
  `EndOff` son offsets de **caracteres** del fichero leído como UTF-8, no de
  bytes.
- `source_snapshot/` guarda los ficheros mutados y los ficheros de test
  enlazados tal como están en el commit.
- Los CSV concatenados (`pmt_dataset_*.csv`) anteponen `Project,Version`,
  porque el mismo `Class`/`Count` o el mismo test aparece en varias versiones.

## 4. Ejecución

1. **Build** de cada versión en su commit (CMake + Ninja, Release) y un
   segundo build instrumentado (`--coverage -O0`).
2. **Línea base**: cada test se ejecuta sin mutar; los que fallan se
   descartan.
3. **Cobertura**: matriz test ↔ línea con `gcov --json-format`, ejecutando
   cada test por separado (equivale a `covMap`).
4. **Mutantes**: por cada mutante se ejecutan todos los tests que cubren su
   línea, 4 en paralelo. Todo test que falla en paralelo se vuelve a ejecutar
   solo y su veredicto es el de esa ejecución aislada.
5. **Muerte de un mutante** (equivalencias con Major):
   - `FAIL`: el test termina con código distinto de 0.
   - `EXC`: el proceso muere por una señal (abort, SIGSEGV, SIGFPE...). Los
     procesos de test se marcan como no volcables para que un crash no espere
     al volcado de memoria del sistema.
   - `TIME`: el test supera su límite, `max(3 s, 10 × t + 2 s)` con `t` lo que
     tarda sin mutar (máximo 60 s), como en Major. Si más de 3 tests de un
     mutante agotan el tiempo, se confirman 3 a solas y, si se repite, se
     aceptan todos (bucle infinito sistemático).
6. **Dataset y verificación**: `pmt.build_dataset` construye los CSV y
   `pmt.verify_dataset` los comprueba en cada versión (ver
   `dataset_versions/verification.md`). La reejecución reaplica 20 mutantes
   KILLED y 20 SURVIVED por versión: 556 en total, porque en aws-c-common_2 a
   _5 uno de los 40 era una comparación con `NULL` quitada después.

Entorno: Ubuntu 24.04, GCC 13.3, CMake 3.28, ejecución nativa
(`builder4c/native/`) en un servidor de 64 hilos. Cada versión registra en
`meta.json` el commit de la herramienta con que se generó (`tool_commit`).

Tiempo: las 14 versiones se procesaron en 8 tandas paralelas (con `nice`, en
un servidor compartido) en unas 10 h de reloj. Cada versión tardó entre 3,5
y 5,2 h (57,5 h en total), sin contar los ~5 min de su verificación.

## 5. Limitaciones conocidas

- **Aserciones** (se corregirá en la próxima generación): los mutantes se
  compilaron en Release (`NDEBUG`) y la cobertura se midió en Debug. Las
  líneas de `assert()`, `AWS_ASSERT`, `AWS_PRECONDITION` y `AWS_POSTCONDITION`
  cuentan como cubiertas, pero en el binario mutado no existen: sus 3.834
  mutantes (aws-c-common 2.003, libyang 1.498, Catch2 333) quedan siempre
  SURVIVED. La herramienta ya compila los mutantes con el mismo tipo de build
  que la cobertura (`mutation_build_type`, Debug por defecto).
- **TRUE/FALSE en libyang** (se corregirá en la próxima generación): libyang
  no incluye `<stdbool.h>`, así que las variantes que escriben `true`/`false`
  (COR de condición simple, ROR `→ TRUE/FALSE`, `&& → FALSE`, `|| → TRUE`)
  no compilaron; faltan unas 2.250 en las cuatro versiones. Ahora se escriben
  `1`/`0` en ese proyecto (`bool_literals`).
- En Catch2 v3.7.0 y posteriores, el cuerpo del constructor de
  `JsonReporter` (lista de inicialización con llaves) no se reconoció como
  función al generar los mutantes y no tiene mutantes.
- **Sin tipos**: los operadores son textuales; un mutante que no compila se
  descarta, pero algunos mutantes válidos pueden ser equivalentes o
  semánticamente extraños (p. ej. `POS → NEG` sobre un `unsigned`).
- **Mutantes no deterministas**: en C/C++ un mutante puede provocar
  comportamiento indefinido (leer fuera de rango) y hacer fallar un test solo
  algunas veces. Su `Status` es el observado en la ejecución; la reejecución
  de la verificación los señala como avisos.
- Algunos tests dependen de la hora actual (formateo de fechas en
  aws-c-common); el kill de un mutante puede repetirse solo con algunos de sus
  `KillingTests`.
- Catch2: los tests de CLI (`--list-*`, `-h`, especificaciones inválidas...)
  no ejecutan ningún `TEST_CASE`; su código es su definición en CMake. Con
  `valgrind` instalado, Catch2 no registra el test de CLI
  `MultiReporter::CapturingReportersDontPropagateStdOut`.
- En C++, el calificador de clase de `Method` se toma del texto: si un método
  se define fuera de la clase con el namespace delante (`ns::Clase::f`), el
  namespace aparece en el calificador.
- Los ficheros son grandes porque `Tests` y `PassingTests` repiten en cada
  fila la lista de tests que cubren el mutante, como en el esquema Java.
- `source_snapshot/` contiene código de los proyectos originales:
  aws-c-common (Apache-2.0), libyang (BSD-3-Clause) y Catch2 (BSL-1.0).
