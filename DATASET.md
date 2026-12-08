# Dataset PMT C/C++: cómo se generó y en qué difiere del de Java

Este documento describe el dataset de *Predictive Mutation Testing* de
`dataset_versions/`: 39 versiones de ocho proyectos C/C++ reales con el mismo
esquema que los datasets Java generados con
[Major](https://mutation-testing.org/) (`<Proyecto>_<versión>_results.csv`, 19
columnas, y `_test_map.csv`). Recoge las decisiones tomadas para generarlo y
todas las diferencias con el dataset Java, para poder interpretar resultados
obtenidos con él.

**Total: 39 versiones de 8 proyectos, 225.569 mutantes (141.057 KILLED /
84.512 SURVIVED) y 22.938 tests, todos enlazados a su fichero de test y
22.913 con su código** (los 25 restantes, en §5). Las 39 versiones pasan la
verificación estática y en la reejecución todos los mutantes evaluados
reproducen su resultado (`dataset_versions/verification.md`); ninguna es
parcial.

Operadores: COR 62.733 (22.761 sobre la condición simple de un `if`/`while`
y 10.578 que sustituyen una condición compuesta entera, `&& → FALSE` y
`|| → TRUE`), ROR 58.736, LVR 45.834, STD 42.667, AOR 15.599. Tipos de
muerte: FAIL 104.894, EXC 27.514, TIME 8.649.

## 1. Versiones y commits

Cada versión es un commit fijo, registrado en `projects_v1/<p>/versions.json` y
en el `meta.json` de la propia versión (`commit`, `version_label`,
`version_date`). Las versiones de un proyecto están separadas en el tiempo,
para el escenario *cross-version* (entrenar con versiones anteriores y probar
en una posterior); los ocho proyectos permiten además el escenario
*cross-project*.

| Proyecto | Versión | Qué es | Fecha | Commit | Ficheros mutados | Candidatos | No compilan | Fuera de presupuesto | Mutantes | KILLED | SURVIVED | Tests |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| CESNET/libyang (C) | `libyang_8` | Defects4C bug 8 | 2021-05-25 | `350a6bf69e03` | 17 | 5.992 | 585 | 5 | 5.402 | 3.481 | 1.921 | 363 |
| CESNET/libyang (C) | `libyang_10` | Defects4C bug 10 | 2022-01-24 | `f128972045a5` | 17 | 7.008 | 732 | 5 | 6.271 | 3.998 | 2.273 | 403 |
| CESNET/libyang (C) | `libyang_13` | Defects4C bug 13 | 2022-05-10 | `140ede9c075c` | 17 | 7.138 | 762 | 5 | 6.371 | 4.088 | 2.283 | 412 |
| CESNET/libyang (C) | `libyang_15` | Defects4C bug 15 | 2022-12-20 | `ea0f96cf45de` | 17 | 7.225 | 765 | 5 | 6.455 | 4.156 | 2.299 | 412 |
| awslabs/aws-c-common (C) | `aws-c-common_1` | v0.9.0 | 2023-07-18 | `5c736d5c39a7` | 14 | 6.202 | 1.982 | 0 | 4.220 | 2.630 | 1.590 | 428 |
| awslabs/aws-c-common (C) | `aws-c-common_2` | v0.10.0 | 2024-10-23 | `f41b772f0de9` | 15 | 6.390 | 2.321 | 0 | 4.069 | 2.548 | 1.521 | 448 |
| awslabs/aws-c-common (C) | `aws-c-common_3` | v0.12.0 | 2025-03-13 | `7fb0071ab881` | 15 | 6.402 | 2.321 | 0 | 4.081 | 2.551 | 1.530 | 451 |
| awslabs/aws-c-common (C) | `aws-c-common_4` | `main` del 2025-10-28 | 2025-10-28 | `192ab0d6ce3b` | 15 | 6.429 | 2.333 | 0 | 4.096 | 2.557 | 1.539 | 463 |
| awslabs/aws-c-common (C) | `aws-c-common_5` | v1.0.0 | 2026-08-25 | `3d274e1af954` | 15 | 7.031 | 2.398 | 0 | 4.633 | 2.880 | 1.753 | 498 |
| catchorg/Catch2 (C++) | `Catch2_1` | v3.1.0 | 2022-07-17 | `97c48e0c343d` | 17 | 2.476 | 611 | 27 | 1.838 | 1.112 | 726 | 432 |
| catchorg/Catch2 (C++) | `Catch2_2` | v3.4.0 | 2023-07-13 | `6e79e682b726` | 17 | 2.464 | 617 | 0 | 1.847 | 1.137 | 710 | 467 |
| catchorg/Catch2 (C++) | `Catch2_3` | v3.7.0 | 2024-08-14 | `31588bb4f56b` | 18 | 2.795 | 710 | 1 | 2.084 | 1.263 | 821 | 537 |
| catchorg/Catch2 (C++) | `Catch2_4` | v3.10.0 | 2025-08-25 | `25319fd3047c` | 18 | 2.825 | 710 | 0 | 2.115 | 1.283 | 832 | 550 |
| catchorg/Catch2 (C++) | `Catch2_5` | `devel` del 2026-09-14 | 2026-09-14 | `02f8b5593a15` | 18 | 3.091 | 757 | 8 | 2.326 | 1.419 | 907 | 597 |
| danmar/cppcheck (C++) | `cppcheck_16` | Defects4C bug 16 | 2019-12-11 | `6f2879a59b2c` | 13 | 20.508 | 7.328 | 0 | 13.180 | 8.692 | 4.488 | 929 |
| danmar/cppcheck (C++) | `cppcheck_20` | Defects4C bug 20 | 2020-12-27 | `f1169bf2b43f` | 13 | 21.672 | 7.766 | 0 | 13.906 | 9.126 | 4.780 | 962 |
| danmar/cppcheck (C++) | `cppcheck_24` | Defects4C bug 24 | 2021-07-30 | `6a81b4c17c87` | 13 | 22.872 | 8.210 | 0 | 14.662 | 9.522 | 5.140 | 992 |
| danmar/cppcheck (C++) | `cppcheck_28` | Defects4C bug 28 | 2022-04-05 | `c4dcfef38564` | 13 | 23.842 | 8.473 | 0 | 15.369 | 9.957 | 5.412 | 1.039 |
| danmar/cppcheck (C++) | `cppcheck_31` | Defects4C bug 31 | 2022-11-10 | `caa6ff7c2a6e` | 13 | 25.140 | 8.724 | 0 | 16.416 | 10.726 | 5.690 | 1.075 |
| fmtlib/fmt (C++) | `fmt_4` | Defects4C bug 4 | 2019-02-26 | `287eaab3b277` | 2 | 749 | 185 | 0 | 564 | 448 | 116 | 114 |
| fmtlib/fmt (C++) | `fmt_7` | Defects4C bug 7 | 2019-12-22 | `e6b37b4aff1a` | 3 | 2.487 | 521 | 0 | 1.966 | 1.541 | 425 | 182 |
| fmtlib/fmt (C++) | `fmt_10` | Defects4C bug 10 | 2020-08-03 | `279d698e1b37` | 3 | 2.559 | 510 | 0 | 2.049 | 1.608 | 441 | 258 |
| fmtlib/fmt (C++) | `fmt_13` | Defects4C bug 13 | 2022-02-17 | `6a1346405949` | 3 | 3.349 | 806 | 0 | 2.543 | 1.756 | 787 | 286 |
| fmtlib/fmt (C++) | `fmt_14` | Defects4C bug 14 | 2022-10-16 | `cd7202e03996` | 3 | 1.692 | 522 | 0 | 1.170 | 683 | 487 | 288 |
| KhronosGroup/SPIRV-Tools (C++) | `SPIRV-Tools_1` | Defects4C bug 1 | 2019-10-18 | `6a9be627c760` | 10 | 5.315 | 2.208 | 0 | 3.107 | 2.034 | 1.073 | 1.345 |
| KhronosGroup/SPIRV-Tools (C++) | `SPIRV-Tools_3` | Defects4C bug 3 | 2019-11-19 | `0391d0823ebf` | 10 | 5.350 | 2.226 | 0 | 3.124 | 2.042 | 1.082 | 1.363 |
| KhronosGroup/SPIRV-Tools (C++) | `SPIRV-Tools_6` | Defects4C bug 6 | 2020-08-13 | `948577c5df3a` | 10 | 5.537 | 2.332 | 0 | 3.205 | 2.084 | 1.121 | 1.408 |
| KhronosGroup/SPIRV-Tools (C++) | `SPIRV-Tools_8` | Defects4C bug 8 | 2022-02-11 | `0ad83f9139da` | 10 | 5.704 | 2.411 | 0 | 3.293 | 2.136 | 1.157 | 1.430 |
| KhronosGroup/SPIRV-Tools (C++) | `SPIRV-Tools_11` | Defects4C bug 11 | 2022-08-10 | `0a43a84e0224` | 10 | 6.069 | 2.587 | 0 | 3.482 | 2.240 | 1.242 | 1.491 |
| libevent/libevent (C) | `libevent_1` | `release-2.1.10-stable` | 2019-05-26 | `64a25bcdf54a` | 8 | 8.872 | 1.311 | 0 | 7.561 | 3.918 | 3.643 | 144 |
| libevent/libevent (C) | `libevent_2` | `release-2.1.12-stable` | 2020-07-05 | `5df3037d1055` | 8 | 8.943 | 1.311 | 0 | 7.632 | 4.025 | 3.607 | 147 |
| libevent/libevent (C) | `libevent_3` | `release-2.2.1-alpha` | 2023-05-21 | `fe9dc8f614db` | 8 | 10.224 | 1.489 | 0 | 8.735 | 4.567 | 4.168 | 178 |
| libevent/libevent (C) | `libevent_4` | `master` del 2025-02-03 | 2025-02-03 | `112421c8fa48` | 8 | 10.449 | 1.494 | 0 | 8.955 | 4.713 | 4.242 | 187 |
| libevent/libevent (C) | `libevent_5` | `master` del 2026-08-29 | 2026-08-29 | `d82464a277d0` | 8 | 10.538 | 1.509 | 0 | 9.029 | 4.767 | 4.262 | 192 |
| nanomsg/nng (C) | `nng_1` | v1.4.0 | 2021-02-07 | `d020adda8f03` | 22 | 7.683 | 1.865 | 0 | 5.818 | 3.779 | 2.039 | 428 |
| nanomsg/nng (C) | `nng_2` | v1.6.0 | 2023-11-26 | `a6de76c0b1e0` | 22 | 7.751 | 1.884 | 1 | 5.866 | 3.836 | 2.030 | 474 |
| nanomsg/nng (C) | `nng_3` | v1.8.0 | 2024-04-21 | `29b73962b939` | 22 | 7.861 | 1.903 | 0 | 5.958 | 3.852 | 2.106 | 513 |
| nanomsg/nng (C) | `nng_4` | v1.10.0 | 2025-01-04 | `82b891248a2a` | 22 | 7.980 | 1.905 | 0 | 6.075 | 3.941 | 2.134 | 524 |
| nanomsg/nng (C) | `nng_5` | v1.12.4 | 2026-08-30 | `d504cf08ae8c` | 22 | 8.001 | 1.905 | 0 | 6.096 | 3.961 | 2.135 | 528 |
| **Total** | | | | | | **314.615** | **88.989** | **57** | **225.569** | **141.057** | **84.512** | **22.938** |

`Candidatos` son los mutantes generados en líneas cubiertas;
`Mutantes = Candidatos − No compilan − Fuera de presupuesto` (ver la
sección 2).

### Versiones

- **Defects4C**: en libyang, cppcheck, fmt y SPIRV-Tools el id de versión es
  el número del bug en la lista de Defects4C (ordenada por fecha) y el commit
  es su `commit_after`, el que arregla el bug. Se eligen bugs espaciados en
  el tiempo en los que existen los ficheros mutados y la suite de tests.
- **libyang** (C): bugs 8, 10, 13 y 15. Del 1 al 5 son libyang 1.x o el
  primer libyang 2, sin los ficheros mutados ni la suite `tests/utests`, y en
  el 6 solo existen 5 de los 17 ficheros mutados.
- **aws-c-common** (C): Defects4C solo tiene un bug, de 2018, en el que faltan
  la mitad de los ficheros; se usan releases separadas en el tiempo, con id
  correlativo por fecha.
- **Catch2** (C++): no está en Defects4C; releases de Catch2 v3 (v2 es otra
  base de código), con id correlativo por fecha.
- **cppcheck** (C++): bugs 16, 20, 24, 28 y 31. Desde el 16 el `testrunner`
  registra cada fixture en CTest y permite ejecutar un caso suelto
  (`testrunner TestX::caso`); antes solo había un test CTest con toda la
  suite.
- **fmt** (C++): bugs 4, 7, 10, 13 y 14 (del 1 al 3 son anteriores a la
  separación en `include/fmt/format-inl.h` + `src/format.cc` que se muta).
- **SPIRV-Tools** (C++): bugs 1, 3, 6, 8 y 11. Las dependencias se descargan
  en la revisión fijada por cada commit (`utils/git-sync-deps`).
- **libevent** (C): no está en Defects4C; releases 2.1.10, 2.1.12 y
  2.2.1-alpha y dos commits de `master` (2025 y 2026), con id correlativo por
  fecha. La 2.1.8 no enlaza con glibc ≥ 2.36, que trae su propio
  `arc4random_addrandom`, y se sustituyó por la 2.1.10.
- **nng** (C): no está en Defects4C; releases v1.4.0, v1.6.0, v1.8.0,
  v1.10.0 y v1.12.4 (serie 1.x), con id correlativo por fecha.

### Ficheros mutados

Criterios generales, por orden de importancia:

1. **Los mismos ficheros en todas las versiones** de un proyecto (`sources`
   de `pmt_overrides.json`), para que las versiones sean comparables en el
   escenario *cross-version*. Un fichero que aún no existe en un commit se
   omite en esa versión (aws-c-common v0.9.0 no tiene `source/cbor.c`;
   Catch2 v3.1.0 y v3.4.0 no tienen `catch_reporter_json.cpp`; fmt bug 4 no
   tiene `src/os.cc`).
2. **Código de la biblioteca**, no tests, ejemplos ni herramientas, y que
   el build de los tests compile (el batch lo comprueba con
   `compile_commands.json`).
3. **Cubiertos por tests propios**: módulos con tests dedicados (un fichero o
   fixture de tests por módulo), para que haya mutantes cubiertos y tests que
   los distingan; los mutantes solo se generan en líneas cubiertas.
4. **Coste por mutante acotado**: se evitan los ficheros que ejecuta toda la
   suite o que incluye toda la suite, porque cada mutante obligaría a
   ejecutar o recompilar casi todos los tests (el núcleo de cppcheck,
   `format.h`/`core.h` de fmt).
5. **Relación con los bugs**: si el proyecto está en Defects4C, se incluyen
   los ficheros de sus bugs cuando cumplen lo anterior.
6. **Volumen**: los suficientes para miles de mutantes por versión, según lo
   que cueste cada mutante en el proyecto.

Aplicación en cada proyecto:

- **libyang** (17 ficheros): los plugins de tipos de datos
  (`src/plugins_types/`: `integer`, `bits`, `union`, `date_and_time`,
  `binary`, `instanceid`, `ipv4/ipv6_address`, `identityref`, `ipv4_prefix`),
  cada uno con su test en `tests/utests/types/`; los analizadores e
  impresores `json.c`, `xml.c` y `path.c`; las tablas hash (`hash_table.c`,
  `tree_data_hash.c`) y dos extensiones (`nacm`, `yangdata`).
- **aws-c-common** (15 ficheros): estructuras de datos y codificadores con su
  propio fichero de tests (`hash_table`, `array_list`, `priority_queue`,
  `ring_buffer`, `lru_cache`, `linked_hash_table`, `string`, `encoding`,
  `uri`, `json`, `xml_parser`, `cbor`, `uuid`, `date_time`,
  `task_scheduler`).
- **Catch2** (18 ficheros): configuración y línea de comandos, especificación
  y filtrado de tests, conversión a texto, utilidades de cadenas y texto, y
  cinco reporters (JUnit, XML, JSON, SonarQube, compacto), todos ejercitados
  por la suite `SelfTest`.
- **cppcheck** (13 ficheros): checks de `lib/check*.cpp`, cada uno probado por
  su propio fixture del `testrunner` (`checkcondition` por `TestCondition`,
  etc.), así que un mutante solo ejecuta los casos de ese fixture. Diez se
  eligieron en la primera generación (`checkcondition`, `checkleakautovar`,
  `checkbool`, `checkstring`, `checksizeof`, `checktype`, `checkassert`,
  `checkvaarg`, `check64bit`, `checkpostfixoperator`) y se añadieron después
  los tres checks más grandes que faltaban (`checkother`, `checkclass` y
  `checkstl`) para que cppcheck sea el proyecto con más mutantes. No se muta
  el núcleo (`tokenize`, `symboldatabase`, `valueflow`, `astutils`...): genera
  muchos mutantes, pero lo ejecuta toda la suite.
- **fmt** (3 ficheros): `format-inl.h`, que solo incluyen `src/format.cc` y
  algunos tests, `src/format.cc` y `src/os.cc`; no `format.h`/`core.h`, que
  incluye toda la suite y obligaría a recompilarla entera por mutante.
- **SPIRV-Tools** (10 ficheros): pases de `source/opt/` presentes en las cinco
  versiones, entre ellos los de los bugs de Defects4C (`ccp_pass`, `fold`,
  `value_number_table`, `upgrade_memory_model`, `register_pressure`),
  probados por los binarios `test_opt`, `test_opt_loops` y `test_reduce`.
- **libevent** (8 ficheros): módulos con su propio grupo de casos en la suite
  `regress`: `http.c`, `evdns.c`, `evrpc.c`, `event_tagging.c`, `listener.c`
  y los bufferevents `ratelim`, `filter` y `pair`. No se muta el núcleo
  (`event.c`, `buffer.c`, `evutil.c`, los backends), que ejecuta toda la
  suite.
- **nng** (22 ficheros): los 17 protocolos SP de `src/sp/protocol/` (req/rep,
  pub/sub, pair 0 y 1, bus, push/pull, survey/respond y sus variantes `x*`),
  cada uno con su test NUTS, y utilidades con test propio (`url.c`,
  `message.c`, `idhash.c`, `base64.c`, `sha1.c`). No se muta el núcleo
  (socket, aio, colas, dialer...), que ejecuta toda la suite, ni las
  plataformas, los transportes, TLS o las herramientas.

### Compilación con GCC 13

Los commits antiguos necesitan ajustes de build (en
`versions.json`/`pmt_overrides.json`, que no tocan el código mutado):
Catch2 v3.1.0 con `-include cstdint`; cppcheck 16, 20 y 24 sin el manejador
de señales de la CLI (`-DNO_UNIX_SIGNAL_HANDLING`: dimensiona un array con
`SIGSTKSZ`, que ya no es constante en glibc ≥ 2.34) y el 16 con
`-include limits`; SPIRV-Tools con `-Wno-error=maybe-uninitialized` para el
googletest que trae y, en las versiones antiguas, el modo `'rU'` de
`utils/update_build_version.py` cambiado a `'r'` (eliminado en
Python 3.11).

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
   matriz de tests incompleta. La fase de mutación de cada versión tiene un
   tope (`mutation_deadline_s`: 12 h en aws-c-common y Catch2, 24 h en
   libyang y fmt, 48 h en SPIRV-Tools, 72 h en cppcheck y 96 h en libevent y
   nng); los candidatos se procesan
   en un orden aleatorio fijo y, si se agotara, la versión quedaría marcada
   como parcial (`partial` en `meta.json`) y su verificación fallaría. En
   este dataset **ninguna versión es parcial**: libyang 10 y 15 (con 12 h) y
   SPIRV-Tools 8 y 11 (con 24 h) no terminaron en la primera pasada y se
   relanzaron completas con el tope actual.
5. **Comparaciones con `NULL`**: Major muta `x == null` solo a `false` (y
   `x != null` a `true`), porque `<`, `<=`, `>`, `>=` no tipan con
   referencias. Al no resolver tipos, el generador aplica la misma regla
   cuando un operando es `NULL`, `nullptr` o `(void *)0`.
6. **`true`/`false` en C sin `<stdbool.h>`**: libyang no incluye
   `<stdbool.h>`, así que en ese proyecto las variantes que escriben un
   booleano (COR de condición simple, ROR `→ TRUE/FALSE`, `&& → FALSE`,
   `|| → TRUE`, LVR `true ↔ false`) escriben `1`/`0` (`bool_literals` en
   `pmt_overrides.json`).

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
| `Method` | `nombre(tipos)` (`withDelimiter(char)`) | igual, con los tipos normalizados (`aws_hash_table_eq(const struct aws_hash_table*,...)`, `hexEscapeChar(std::ostream&,unsigned char)`) y, en C++, la clase del método (`TrackerBase::isComplete()`, `TestSpec::Filter::matches(TestCaseInfo const&)`), con los argumentos si es una especialización de plantilla (`cache_accessor<float>::compute_mul(...)`) |
| Nombre de test (`TestMethod`, `Tests`...) | `paquete.ClaseTest.metodo` | `<fichero del test>.<caso>` (ver abajo) |
| `SrcMethodKey`, `MutSrcLineNo`, `SrcLines` | método completo | función completa (desde la línea de su nombre, sin la llave final); un bloque abierto por una macro dentro de una función (`LY_ARRAY_FOR(...) {`) no se toma como función; en un constructor con lista de inicialización (`X::X(int a) : m_a(a), m_b{} {`) la función empieza en la firma del constructor |
| `TestMethodCode` | el método de test | el código del caso con la granularidad más fina disponible (ver abajo) |
| `MatchingIdx` | vacío | vacío |

Cómo se ejecuta y de dónde sale cada test:

- Un test es una entrada de CTest o, cuando una entrada ejecuta un binario con
  muchos casos, cada uno de esos casos. En `raw/testMap.csv` se guarda el
  nombre con el que se ejecuta (`ctest.<proyecto>[<test ctest>/<caso>]`) y en
  `*_test_sources.csv` la columna `CtestId`.
- En el dataset el nombre es `<fichero del test>.<caso>`: el fichero hace de
  clase (ruta sin extensión, con puntos) y el caso de método, con `.` y `/`
  cambiados por `_`, de modo que el último `.` separa siempre clase y caso.
  Ejemplos: `tests.hash_table_test.test_hash_table_eq` (aws-c-common),
  `tests.utests.schema.test_schema_stmts.test_identity` (libyang),
  `test.testcondition.alwaysTrue` (cppcheck),
  `test.opt.ccp_test.CCPTest_CCPNoChangeFailureWithUnfoldableInstr` (gtest:
  `Suite_Caso`) y `test.opt.fold_test.TestCase_FloatVectorInstructionFoldingTest_Case_0`
  (gtest parametrizado: `Prefijo_Suite_Caso_N`).
- `*_test_sources.csv` da para cada test el fichero, la línea, la función, la
  granularidad, la estrategia de enlace, el comando y una URL permanente a esa
  línea en el commit.

| Proyecto | Qué es cada test | Cómo se ejecuta un caso |
|---|---|---|
| aws-c-common | un `AWS_TEST_CASE` (CTest ya los registra uno a uno) | `ctest -R ^<nombre>$` |
| libyang | una función `UTEST()` de un binario cmocka `utest_<x>` | `ctest -R ^utest_<x>$` con `CMOCKA_TEST_FILTER=<función>` (shim `LD_PRELOAD`) |
| Catch2 | un `TEST_CASE` de `SelfTest` (la suite `RunTests` dividida en sus casos) o un `add_test` de CTest | `SelfTest "<nombre del TEST_CASE>"` o `ctest -R ^<nombre>$` |
| cppcheck | un `TEST_CASE(x)` de un fixture del `testrunner` | `testrunner TestX::x` |
| fmt, SPIRV-Tools | un caso de un binario googletest (`TEST`, `TEST_F` o una instancia de un `TEST_P`) | `GTEST_FILTER=Suite.Caso ctest -R ^<binario>$` |
| libevent | un caso de la suite `regress` (tinytest, `grupo/caso`) con el backend `timerfd_EPOLL`, o un test CTest de otro binario (`test-ratelim`, `test-fdleak`...) | `regress grupo/caso` con el `ENVIRONMENT` de su test CTest (fija el backend), o el comando del test CTest |
| nng | un caso de un test NUTS (acutest) o un test antiguo (convey, compat) entero | `<binario> "<nombre del caso>"` o el comando registrado en CTest, con los puertos de su franja (§4) |

| Granularidad | `TestMethodCode` |
|---|---|
| `function` | la función del caso: `AWS_TEST_CASE`, `UTEST` de cmocka (también cuando el `main()` que la registra está en otro fichero), `TEST_CASE` de Catch2 o de cppcheck, `TEST`/`TEST_F`/`TEST_P` de googletest (todas las instancias de un `TEST_P` comparten su código), función de un `REGISTER_TEST_CASE`, la función de la tabla `{ "nombre", fn }` de un test NUTS (nng) o la de la tabla `testcase_t` de tinytest (libevent, leída tras el preprocesador; en los casos *legacy* la función real es el quinto campo) |
| `section` | el `TEST_CASE` sin las `SECTION` que ese test no ejecuta (Catch2 `-c <sección>`) |
| `macro` | la invocación de la macro que genera el test, su `#define` expandido y las funciones que recibe |
| `ctest` | la definición del test en CMake (`add_test`, `set_tests_properties` y el comando resuelto): tests que no ejecutan ningún caso de un fichero de tests (CLI de Catch2, pruebas de rendimiento `inproc_thr`/`inproc_lat` de nng) |
| `file` | el fichero completo, cuando el test ejecuta un fichero entero (scripts, fuzzers, tests antiguos de nng que se ejecutan enteros, binarios de libevent fuera de `regress`) |

Otros ficheros:

- `raw/` contiene la salida estilo Major (`mutants.log`, `testMap.csv`,
  `covMap.csv`, `killMap.csv`, `kill.csv`, `summary.csv`) más `test_sources.csv`,
  `ctest_tests.json`, `mutant_locations.csv`, `test_timeouts.csv`, `meta.json` y
  `mutation.log`. `mutants.log` conserva los `::` de C++ en la localización.
  `from`/`to` no pueden contener `:`, que es el separador de campos: un `::`
  en el texto de una condición COR se escribe `.` (`std.getline( f, line )`),
  como un paquete Java. El cambio se aplica a todo el texto de la condición,
  también dentro de literales: `Token::Match(variable, "%var% ::|.")` queda
  en `from` como `Token.Match(variable, "%var% .|.")`. Afecta casi solo a
  cppcheck (condiciones con `Token::Match`/`Token::simpleMatch`) y solo al
  raw: `Before`, `After` y `Body` conservan el texto original.
- `mutant_locations.csv` da la posición exacta de cada mutante; `StartOff` y
  `EndOff` son offsets de **caracteres** del fichero leído como UTF-8, no de
  bytes.
- `source_snapshot/` guarda los ficheros mutados y los ficheros de test
  enlazados tal como están en el commit.
- Los CSV concatenados (`pmt_dataset_*.csv`) anteponen `Project,Version`,
  porque el mismo `Class`/`Count` o el mismo test aparece en varias versiones.

## 4. Ejecución

1. **Build** de cada versión en su commit (CMake + Ninja) en **Debug**, el
   mismo tipo de build con que se mide la cobertura: las aserciones
   (`assert`, `AWS_ASSERT`, `AWS_PRECONDITION`...) existen en el binario
   mutado y sus mutantes se pueden matar. Un segundo build instrumentado
   (`--coverage -O0`) mide la cobertura.
2. **Línea base**: cada test se ejecuta sin mutar; los que fallan se
   descartan.
3. **Cobertura**: matriz test ↔ línea con `gcov --json-format`, ejecutando
   cada test por separado (equivale a `covMap`), con un tope de 4 h por
   versión. Se miden primero los tests cuyo nombre menciona un fichero
   mutado (o parte de su nombre) y después el resto. Solo SPIRV-Tools llega
   al tope (ver la sección 5).
4. **Mutantes**: por cada mutante se ejecutan todos los tests que cubren su
   línea, 4 en paralelo (12 en libevent y nng, cuyos tests pasan casi todo el
   tiempo esperando a temporizadores y sockets). Todo test que falla en
   paralelo se vuelve a ejecutar solo y su veredicto es el de esa ejecución
   aislada.
   - **Puertos (nng)**: CMake registra los tests antiguos de nng con un puerto
     TCP fijo por test (`-p TEST_PORT=13000`, `compat_bus 13480`) y los NUTS
     se reparten los puertos con un fichero contador en el directorio de
     build. Con varias versiones y tests a la vez en la misma máquina, dos
     ejecuciones podían usar el mismo puerto y una fallaba sin relación con
     el mutante. Cada ejecución de un test de nng reserva una franja de
     puertos libre (`pmt/port_slots.py`, un bloqueo por franja que el sistema
     libera aunque el proceso muera) y recibe sus propios puertos: los tests
     antiguos se llaman con su comando registrado y el puerto de la franja, y
     los NUTS con su propio fichero contador. La verificación reconstruye los
     mismos comandos. Con 10 copias de `nng.tcp` a la vez fallan 9 con el
     puerto fijo y ninguna con las franjas.
5. **Muerte de un mutante** (equivalencias con Major):
   - `FAIL`: el test termina con código distinto de 0.
   - `EXC`: el proceso muere por una señal (abort, SIGSEGV, SIGFPE...). Los
     procesos de test se marcan como no volcables para que un crash no espere
     al volcado de memoria del sistema.
   - `TIME`: el test supera su límite, `max(3 s, 10 × t + 2 s)` con `t` lo que
     tarda sin mutar (máximo 60 s, 120 s en cppcheck y SPIRV-Tools), como en
     Major. Si más de 3 tests de un mutante agotan el tiempo, se confirman 3 a
     solas y, si se repite, se aceptan todos (bucle infinito sistemático).
6. **Dataset y verificación**: `pmt.build_dataset` construye los CSV y
   `pmt.verify_dataset` los comprueba en cada versión (ver
   `dataset_versions/verification.md`). La reejecución reaplica 20 mutantes
   KILLED y 20 SURVIVED por versión (1.560 en total). Se pudieron evaluar
   1.546 y todos reproducen su resultado. Los 14 restantes no se pueden
   evaluar porque un test que los cubre ya fallaba sin mutar al
   reejecutarlo (aviso `replay_test_rojo_sin_mutar`): 4 SURVIVED de
   aws-c-common_4 y _5 (`test_scheduler_cancellation_for_pending_scheduled_task`,
   que depende de tiempos del planificador), 1 de libevent_2 y 9 de nng
   (tests de red sensibles a la carga de la máquina).
7. **Correcciones posteriores** (`pmt.fix_raw`, sin repetir la mutación,
   anotadas en `post_fixes` del `meta.json`): en fmt 7, 10, 13 y 14 el
   `Method` de 28 a 301 mutantes por versión recibe los argumentos de la
   especialización de plantilla (`cache_accessor<float>` frente a
   `cache_accessor<double>`, que antes compartían nombre); en SPIRV-Tools 6,
   8 y 11 un test gtest listado dos veces (dos `TEST_F(PassClassTest,
   UnreachableMerge)` en ficheros distintos del mismo binario, que el filtro
   ejecuta siempre juntos) queda como un solo test; y en las cinco versiones
   de SPIRV-Tools los casos de `TEST_P` instanciados (unos 700 por versión)
   se enlazan a su `TEST_P` (antes, a un fichero que no era de tests). Los
   CSV se regeneraron con la herramienta corregida y se volvieron a
   verificar.

Entorno: Ubuntu 24.04, GCC 13.3, CMake 3.28, ejecución nativa
(`builder4c/native/`) en un servidor compartido de 64 hilos, con `nice`. Cada
versión registra en `meta.json` el commit de la herramienta con que se generó
(`tool_commit`).

Tiempo: una primera pasada con 22 tandas paralelas (2026-11-30 22:48 →
2026-12-02 03:30, ~29 h de reloj), el relanzamiento de las cuatro versiones
que agotaron su tope (~21 h) y la regeneración de cppcheck con los 13
ficheros (5 tandas, 2026-12-04 11:50 → 2026-12-05 20:42, ~33 h). libevent y
nng se generaron con 5 tandas cada uno: libevent del 2026-12-06 10:31 al
2026-12-08 02:43 y nng, relanzado con el aislamiento de puertos, del
2026-12-07 08:48 al 2026-12-08 08:55. Cada versión tardó entre 0,8 h (fmt 4)
y 40 h (libevent 5); 639 h de cómputo en total (detalle en
`dataset_versions/report.md`).

## 5. Limitaciones conocidas

- **SPIRV-Tools, cobertura medida solo en parte de la suite, sin efecto en
  el dataset**: sus binarios gtest suman entre 53.773 y 57.028 casos por
  versión y en el tope de 4 h se midió la cobertura de unos 20.100–23.000.
  La medición recorre primero los casos cuyo nombre menciona un pase mutado
  y después el resto en el orden de CTest, y en las cinco versiones el tope
  llegó en `test_val_capability`: todo lo no medido es del validador
  (`test_val_*`), que no ejecuta el optimizador (ninguno de los ~14.900 casos
  del validador que sí se midieron cubre el código mutado). Se comprobó
  además, listando los casos con `--gtest_list_tests` en cada versión, que
  los binarios del optimizador están medidos al 100 %: `test_opt` (2.124 a
  2.406 casos según la versión), `test_opt_loops` (178–191), `test_reduce`
  (72–82), `test_dominator_analysis` (20–21) y el test de línea de comandos
  de `spirv-opt`. Por tanto ningún caso no medido podría cubrir ni matar un
  mutante.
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
- googletest: dos casos con el mismo nombre completo en un binario (en
  espacios de nombres anónimos de ficheros distintos) son un solo test, porque
  el filtro los ejecuta juntos; su código es el de una de las dos
  definiciones.
- **libevent, un solo backend**: CTest registra cada test de `regress` una vez
  por backend de eventos (EPOLL, POLL, SELECT, changelist, signalfd...),
  que ejecutan el mismo código de los ficheros mutados; se usa solo
  `timerfd_EPOLL` (el de Linux por defecto) y se excluye el resto.
- **libevent, 25 tests sin código**: en cada versión 5 casos de `regress`
  (`http_basic`, `evtag_int`, `evtag_fuzz`, `evtag_encoding` y `evtag_peek`)
  están enlazados a su fichero, línea y función en `*_test_sources.csv`, pero
  su `TestMethodCode` queda vacío: el extractor no reconoce la función
  (`http_basic_test` tiene su firma partida con `\`, y en `regress.c` un
  `#ifdef` con un `if (` distinto en cada rama desequilibra los paréntesis
  hasta el final del fichero). No afecta a ningún mutante.
- **nng, tests excluidos**: las pruebas de estrés de duración fija
  (`nng.reqstress`, `nng.multistress`, 30 s; `nng.nonblock`, 15 s), que
  generan carga aleatoria durante un tiempo fijo y triplicaban el coste por
  mutante; los tests de `nngcat` (la herramienta de línea de comandos, que no
  se muta), que usan direcciones fijas (`ipc:///tmp/nngcat_*`,
  `tcp://127.0.0.1:27272`); y `nng.httpclient`, que necesita acceso a
  internet y falla en la línea base. Los tests antiguos de nng
  (convey/compat) se ejecutan enteros: cubren varios protocolos a la vez.
- En la línea base algunos tests de red pueden fallar por la carga de la
  máquina y se descartan como cualquier test rojo (dos casos de
  `compat_tcp_test` en nng 1 y uno en nng 3).
- En C++, el calificador de clase de `Method` se toma del texto: si un método
  se define fuera de la clase con el namespace delante (`ns::Clase::f`), el
  namespace aparece en el calificador.
- Los ficheros son grandes porque `Tests` y `PassingTests` repiten en cada
  fila la lista de tests que cubren el mutante, como en el esquema Java.
- `source_snapshot/` contiene código de los proyectos originales:
  aws-c-common (Apache-2.0), libyang (BSD-3-Clause), Catch2 (BSL-1.0),
  cppcheck (GPL-3.0), fmt (MIT), SPIRV-Tools (Apache-2.0), libevent
  (BSD-3-Clause) y nng (MIT).

## 6. Cambios respecto a generaciones anteriores

Respecto a la del 2026-12-05 (29 versiones de 6 proyectos, 153.844
mutantes), que se conserva entera:

- Dos proyectos nuevos en C, cinco versiones cada uno: libevent (41.912
  mutantes, de 7.561 a 9.029 por versión) y nng (29.813, de 5.818 a 6.096).
  Sus suites se ejecutan caso a caso con dos modos nuevos: tinytest
  (`regress grupo/caso`) y NUTS/acutest (`<binario> "<caso>"`).
- Aislamiento de puertos entre tests en paralelo (§4). Una primera
  generación de nng sin él daba, en nng 1, un 9,5 % de mutantes KILLED solo
  por tests de red y un 71 % de KILLED; con él, un 1,1 % y un 65 %. Se
  descartó entera y no forma parte del dataset.

Respecto a la del 2026-11-29 (14 versiones de libyang, aws-c-common y
Catch2, 51.246 mutantes), que se sustituyó entera:

- Tres proyectos nuevos (cppcheck, fmt y SPIRV-Tools, cinco versiones cada
  uno, de Defects4C). cppcheck, con 13 ficheros de checks, es el proyecto
  con más mutantes (73.533, de 13.180 a 16.416 por versión).
- Mutantes compilados en Debug como la cobertura: antes, en Release
  (`NDEBUG`), los mutantes en líneas de aserciones (3.834) quedaban siempre
  SURVIVED.
- libyang con `1`/`0` en lugar de `true`/`false` (unas 2.250 variantes que
  antes no compilaban).
- Constructores con lista de inicialización: su ventana empieza en la firma
  (antes, en el último inicializador; en Catch2 el constructor de
  `JsonReporter` no tenía mutantes).
- Comparaciones con `NULL` con la regla de Major desde la generación (antes se
  quitaron 458 mutantes después de generarlos).
- Calificador con los argumentos de las especializaciones de plantilla,
  tests gtest parametrizados enlazados a su `TEST_P` y nombres de caso
  completos aunque lleven `/` (unos 10 casos de Catch2 por versión, antes
  recortados a su último tramo).
