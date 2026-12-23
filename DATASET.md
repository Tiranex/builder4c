# Dataset PMT C/C++: cómo se generó y en qué difiere del de Java

Este documento describe el dataset de *Predictive Mutation Testing* de
`dataset_versions/`: 39 versiones de ocho proyectos C/C++ reales con el mismo
esquema que los datasets Java generados con
[Major](https://mutation-testing.org/) (`<Proyecto>_<versión>_results.csv`, 19
columnas, y `_test_map.csv`). Recoge las decisiones tomadas para generarlo y
todas las diferencias con el dataset Java, para poder interpretar resultados
obtenidos con él.

**Total: 39 versiones de 8 proyectos, 230.408 mutantes (144.018 KILLED /
86.390 SURVIVED) y 22.840 tests, todos enlazados a su fichero de test y
con su código**. Las 39 versiones pasan la verificación estática y ninguna
es parcial. En aws-c-common, libevent y nng los kills se reejecutaron con
un límite de al menos 60 s y sin los tests inestables (§4, punto 9), y los
resultados que cambian de una ejecución a otra, sean de un mutante o de un
par mutante–test, no forman parte del dataset (§4, punto 10). La reejecución
de la verificación está en `dataset_versions/verification.md`.

Operadores: COR 62.702 (22.739 sobre la condición simple de un `if`/`while`
y 10.573 que sustituyen una condición compuesta entera, `&& → FALSE` y
`|| → TRUE`), ROR 58.706, LVR 45.880, STD 42.598, AOR 15.617, LOR 3.961,
SOR 547 y ORU 397. Tipos de muerte: FAIL 108.250, EXC 27.839, TIME 7.929.

## 1. Versiones y commits

Cada versión es un commit fijo, registrado en `projects_v1/<p>/versions.json` y
en el `meta.json` de la propia versión (`commit`, `version_label`,
`version_date`). Las versiones de un proyecto están separadas en el tiempo,
para el escenario *cross-version* (entrenar con versiones anteriores y probar
en una posterior); los ocho proyectos permiten además el escenario
*cross-project*.

| Proyecto | Versión | Qué es | Fecha | Commit | Ficheros mutados | Candidatos | No compilan | Fuera de presupuesto | Mutantes | KILLED | SURVIVED | Tests |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| CESNET/libyang (C) | `libyang_8` | Defects4C bug 8 | 2021-05-25 | `350a6bf69e03` | 17 | 6.247 | 649 | 5 | 5.593 | 3.620 | 1.973 | 363 |
| CESNET/libyang (C) | `libyang_10` | Defects4C bug 10 | 2022-01-24 | `f128972045a5` | 17 | 7.284 | 800 | 5 | 6.479 | 4.154 | 2.325 | 403 |
| CESNET/libyang (C) | `libyang_13` | Defects4C bug 13 | 2022-05-10 | `140ede9c075c` | 17 | 7.420 | 832 | 6 | 6.582 | 4.241 | 2.341 | 412 |
| CESNET/libyang (C) | `libyang_15` | Defects4C bug 15 | 2022-12-20 | `ea0f96cf45de` | 17 | 7.518 | 833 | 6 | 6.679 | 4.321 | 2.358 | 412 |
| awslabs/aws-c-common (C) | `aws-c-common_1` | v0.9.0 | 2023-07-18 | `5c736d5c39a7` | 14 | 6.308 | 1.992 | 0 | 4.316 | 2.701 | 1.615 | 426 |
| awslabs/aws-c-common (C) | `aws-c-common_2` | v0.10.0 | 2024-10-23 | `f41b772f0de9` | 15 | 6.495 | 2.332 | 0 | 4.163 | 2.622 | 1.541 | 448 |
| awslabs/aws-c-common (C) | `aws-c-common_3` | v0.12.0 | 2025-03-13 | `7fb0071ab881` | 15 | 6.507 | 2.332 | 0 | 4.175 | 2.627 | 1.548 | 451 |
| awslabs/aws-c-common (C) | `aws-c-common_4` | `main` del 2025-10-28 | 2025-10-28 | `192ab0d6ce3b` | 15 | 6.537 | 2.344 | 0 | 4.193 | 2.636 | 1.557 | 463 |
| awslabs/aws-c-common (C) | `aws-c-common_5` | v1.0.0 | 2026-08-25 | `3d274e1af954` | 15 | 7.182 | 2.409 | 0 | 4.773 | 2.990 | 1.783 | 498 |
| catchorg/Catch2 (C++) | `Catch2_1` | v3.1.0 | 2022-07-17 | `97c48e0c343d` | 17 | 2.654 | 746 | 26 | 1.882 | 1.156 | 726 | 432 |
| catchorg/Catch2 (C++) | `Catch2_2` | v3.4.0 | 2023-07-13 | `6e79e682b726` | 17 | 2.652 | 762 | 0 | 1.890 | 1.180 | 710 | 467 |
| catchorg/Catch2 (C++) | `Catch2_3` | v3.7.0 | 2024-08-14 | `31588bb4f56b` | 18 | 2.992 | 867 | 3 | 2.122 | 1.299 | 823 | 537 |
| catchorg/Catch2 (C++) | `Catch2_4` | v3.10.0 | 2025-08-25 | `25319fd3047c` | 18 | 3.019 | 864 | 0 | 2.155 | 1.321 | 834 | 550 |
| catchorg/Catch2 (C++) | `Catch2_5` | `devel` del 2026-09-14 | 2026-09-14 | `02f8b5593a15` | 18 | 3.297 | 917 | 14 | 2.366 | 1.452 | 914 | 597 |
| danmar/cppcheck (C++) | `cppcheck_16` | Defects4C bug 16 | 2019-12-11 | `6f2879a59b2c` | 13 | 20.864 | 7.613 | 0 | 13.251 | 8.731 | 4.520 | 929 |
| danmar/cppcheck (C++) | `cppcheck_20` | Defects4C bug 20 | 2020-12-27 | `f1169bf2b43f` | 13 | 22.061 | 8.072 | 0 | 13.989 | 9.197 | 4.792 | 962 |
| danmar/cppcheck (C++) | `cppcheck_24` | Defects4C bug 24 | 2021-07-30 | `6a81b4c17c87` | 13 | 23.252 | 8.550 | 0 | 14.702 | 9.551 | 5.151 | 992 |
| danmar/cppcheck (C++) | `cppcheck_28` | Defects4C bug 28 | 2022-04-05 | `c4dcfef38564` | 13 | 24.237 | 8.828 | 0 | 15.409 | 9.988 | 5.421 | 1.039 |
| danmar/cppcheck (C++) | `cppcheck_31` | Defects4C bug 31 | 2022-11-10 | `caa6ff7c2a6e` | 13 | 25.557 | 9.095 | 0 | 16.462 | 10.757 | 5.705 | 1.075 |
| fmtlib/fmt (C++) | `fmt_4` | Defects4C bug 4 | 2019-02-26 | `287eaab3b277` | 2 | 806 | 199 | 0 | 607 | 488 | 119 | 114 |
| fmtlib/fmt (C++) | `fmt_7` | Defects4C bug 7 | 2019-12-22 | `e6b37b4aff1a` | 3 | 2.626 | 554 | 0 | 2.072 | 1.639 | 433 | 182 |
| fmtlib/fmt (C++) | `fmt_10` | Defects4C bug 10 | 2020-08-03 | `279d698e1b37` | 3 | 2.698 | 543 | 0 | 2.155 | 1.700 | 455 | 259 |
| fmtlib/fmt (C++) | `fmt_13` | Defects4C bug 13 | 2022-02-17 | `6a1346405949` | 3 | 3.509 | 837 | 0 | 2.672 | 1.860 | 812 | 287 |
| fmtlib/fmt (C++) | `fmt_14` | Defects4C bug 14 | 2022-10-16 | `cd7202e03996` | 3 | 1.787 | 538 | 0 | 1.249 | 731 | 518 | 289 |
| KhronosGroup/SPIRV-Tools (C++) | `SPIRV-Tools_1` | Defects4C bug 1 | 2019-10-18 | `6a9be627c760` | 10 | 5.383 | 2.252 | 0 | 3.131 | 2.059 | 1.072 | 1.316 |
| KhronosGroup/SPIRV-Tools (C++) | `SPIRV-Tools_3` | Defects4C bug 3 | 2019-11-19 | `0391d0823ebf` | 10 | 5.418 | 2.270 | 0 | 3.148 | 2.067 | 1.081 | 1.334 |
| KhronosGroup/SPIRV-Tools (C++) | `SPIRV-Tools_6` | Defects4C bug 6 | 2020-08-13 | `948577c5df3a` | 10 | 5.607 | 2.378 | 0 | 3.229 | 2.109 | 1.120 | 1.408 |
| KhronosGroup/SPIRV-Tools (C++) | `SPIRV-Tools_8` | Defects4C bug 8 | 2022-02-11 | `0ad83f9139da` | 10 | 5.774 | 2.457 | 0 | 3.317 | 2.159 | 1.158 | 1.430 |
| KhronosGroup/SPIRV-Tools (C++) | `SPIRV-Tools_11` | Defects4C bug 11 | 2022-08-10 | `0a43a84e0224` | 10 | 6.139 | 2.633 | 0 | 3.506 | 2.264 | 1.242 | 1.491 |
| libevent/libevent (C) | `libevent_1` | `release-2.1.10-stable` | 2019-05-26 | `64a25bcdf54a` | 8 | 9.238 | 1.351 | 0 | 7.877 | 4.032 | 3.845 | 143 |
| libevent/libevent (C) | `libevent_2` | `release-2.1.12-stable` | 2020-07-05 | `5df3037d1055` | 8 | 9.327 | 1.357 | 0 | 7.958 | 4.142 | 3.816 | 146 |
| libevent/libevent (C) | `libevent_3` | `release-2.2.1-alpha` | 2023-05-21 | `fe9dc8f614db` | 8 | 10.698 | 1.543 | 0 | 9.148 | 4.727 | 4.421 | 177 |
| libevent/libevent (C) | `libevent_4` | `master` del 2025-02-03 | 2025-02-03 | `112421c8fa48` | 8 | 10.919 | 1.544 | 0 | 9.369 | 4.885 | 4.484 | 186 |
| libevent/libevent (C) | `libevent_5` | `master` del 2026-08-29 | 2026-08-29 | `d82464a277d0` | 8 | 11.008 | 1.559 | 0 | 9.441 | 4.937 | 4.504 | 191 |
| nanomsg/nng (C) | `nng_1` | v1.4.0 | 2021-02-07 | `d020adda8f03` | 22 | 7.805 | 1.865 | 0 | 5.891 | 3.829 | 2.062 | 422 |
| nanomsg/nng (C) | `nng_2` | v1.6.0 | 2023-11-26 | `a6de76c0b1e0` | 22 | 7.879 | 1.884 | 1 | 5.983 | 3.893 | 2.090 | 468 |
| nanomsg/nng (C) | `nng_3` | v1.8.0 | 2024-04-21 | `29b73962b939` | 22 | 7.990 | 1.903 | 0 | 6.077 | 3.922 | 2.155 | 505 |
| nanomsg/nng (C) | `nng_4` | v1.10.0 | 2025-01-04 | `82b891248a2a` | 22 | 8.109 | 1.905 | 0 | 6.186 | 4.005 | 2.181 | 516 |
| nanomsg/nng (C) | `nng_5` | v1.12.4 | 2026-08-30 | `d504cf08ae8c` | 22 | 8.130 | 1.905 | 0 | 6.211 | 4.026 | 2.185 | 520 |
| **Total** | | | | | | **322.933** | **92.314** | **66** | **230.408** | **144.018** | **86.390** | **22.840** |

`Candidatos` son los mutantes generados en líneas cubiertas;
`Mutantes = Candidatos − No compilan − Fuera de presupuesto` (ver la
sección 2), salvo en libevent y nng, donde además salen los mutantes que
solo cubrían tests excluidos por inestables (67; §4, punto 9) y los no
deterministas (78; §4, punto 10).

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

### Compilación con GCC 15

Todas las versiones se compilan con GCC 15.2 y CMake 4.2 (Ubuntu 26.04). Los
commits antiguos necesitan ajustes de build (en
`versions.json`/`pmt_overrides.json`, que no tocan el código mutado):
Catch2 v3.1.0 con `-include cstdint`; cppcheck 16, 20 y 24 sin el manejador
de señales de la CLI (`-DNO_UNIX_SIGNAL_HANDLING`: dimensiona un array con
`SIGSTKSZ`, que ya no es constante en glibc ≥ 2.34), el 16 con
`-include limits` y el 24 con `-include cstdint` (`lib/token.h` usa
`uint64_t` sin incluir su cabecera); SPIRV-Tools con
`-Wno-error=maybe-uninitialized -include cstdint` para el googletest que trae
(usa `uintptr_t` sin incluir `<cstdint>`) y, en las versiones antiguas, el
modo `'rU'` de `utils/update_build_version.py` cambiado a `'r'` (eliminado
en Python 3.11); libyang con `-Wno-error=incompatible-pointer-types` (sus tests
cmocka pasan punteros de tipos incompatibles, que GCC ≥ 14 trata como error
y antes era un aviso).

Desde GCC 15, libstdc++ activa sus aserciones (`_GLIBCXX_ASSERTIONS`) en los
builds sin optimización, como los Debug del dataset: un acceso fuera de rango
a un `std::vector` o la desreferencia de un `unique_ptr` vacío abortan el
proceso en lugar de ser comportamiento indefinido silencioso. En los
proyectos C++ (Catch2, cppcheck, fmt y SPIRV-Tools) un mutante que provoca
uno de esos accesos muere como `EXC`, y un test con uno de esos fallos en el
código original es rojo (§5, SPIRV-Tools 1 y 3).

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
   este dataset **ninguna versión es parcial** (en la generación del
   2026-12-03, libyang 10 y 15 con 12 h y SPIRV-Tools 8 y 11 con 24 h no
   terminaron y se relanzaron completas; de ahí los topes actuales).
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
| LOR | `& \| ^` binarios (no el `&` de dirección ni el de referencia) | cada uno por los otros dos |
| SOR | `<< >>` | `<< ↔ >>` |
| ORU | `-x`, `~x`, `+x` unarios (no sobre literales: el signo de un literal es de LVR) | cada uno por los otros dos |

De los nueve operadores de Major solo falta **EVR** (sustituir una expresión
por un valor por defecto): se ha dejado fuera porque el dataset Java de
referencia no contiene ningún mutante de este operador.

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
  `Body`); en ROR, AOR, LOR, SOR y ORU solo cambia el operador.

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
     puerto fijo y ninguna con las franjas. Aun así, esos puertos caen en el
     rango efímero de Linux y podían chocar con sockets de otros procesos;
     en la corrección del punto 9 cada test de libevent y nng se ejecuta
     además en su propio espacio de red y con su propio `/tmp`.
5. **Muerte de un mutante** (equivalencias con Major):
   - `FAIL`: el test termina con código distinto de 0.
   - `EXC`: el proceso muere por una señal (abort, SIGSEGV, SIGFPE...). Los
     procesos de test se marcan como no volcables para que un crash no espere
     al volcado de memoria del sistema.
   - `TIME`: el test supera su límite, `max(3 s, 10 × t + 2 s)` con `t` lo que
     tarda sin mutar (máximo 60 s, 120 s en cppcheck y SPIRV-Tools), como en
     Major. Si más de 3 tests de un mutante agotan el tiempo, se confirman 3 a
     solas y, si se repite, se aceptan todos (bucle infinito sistemático).
     Como casi todos los tests tardan centésimas, el límite efectivo es casi
     siempre el mínimo, 3 s; en aws-c-common, libevent y nng los kills se
     juzgaron después de nuevo con al menos 60 s (punto 9).
6. **Dataset y verificación**: `pmt.build_dataset` construye los CSV y
   `pmt.verify_dataset` los comprueba en cada versión (ver
   `dataset_versions/verification.md`). La reejecución reaplica 20 mutantes
   KILLED y 20 SURVIVED por versión; en aws-c-common y libevent, 40 y 40, y
   en nng, 60 y 60, sobre la versión corregida del punto 9 (2.360 en
   total). Todos se pudieron evaluar y todos reproducen su resultado; 2 de
   ellos (nng 4) salieron después del dataset por no deterministas
   (punto 10). En 4 mutantes KILLED de nng alguno de sus `KillingTests` no
   falló esa vez, aunque otro test sí repitió el kill; esos pares también se
   han quitado. En una generación anterior, 28
   de 1.959 no se pudieron evaluar porque un test que los cubría fallaba sin
   mutar en esa ejecución.
7. **Código de 5 tests de libevent** (las cinco versiones): el extractor no
   reconocía `http_basic_test`, cuya firma acaba en `\` (continuación de
   línea), ni las funciones de `regress.c` que siguen a un `#ifdef WNOWAIT`
   con un `if (` distinto en cada rama (los paréntesis quedaban abiertos
   hasta el final del fichero), así que `evtag_int`, `evtag_fuzz`,
   `evtag_encoding` y `evtag_peek` tenían `TestMethodCode` vacío. Corregido
   el extractor (cada rama de un `#if` empieza con los paréntesis que había
   antes de la directiva; la `\` final fuera de las directivas no corta la
   firma), se regeneraron los CSV desde `source_snapshot/` sin repetir la
   mutación: `results.csv` sale idéntico byte a byte y en `test_map` solo
   cambian esos 5 tests, que pasan a tener código (`post_fixes` en
   `meta.json`, verificación estática repetida). La verificación estática
   de las 39 versiones con el extractor corregido da los mismos `Method`,
   ventanas y `SrcLines` en todas. Las correcciones posteriores de
   generaciones anteriores (especializaciones de plantilla en fmt, tests
   gtest repetidos y `TEST_P` instanciados en SPIRV-Tools) ya están en la
   herramienta con la que se generó esta versión del dataset.
8. **Límite de tiempo mal calibrado** (aws-c-common 3 y 5):
   `rw_lock_is_actually_rw_lock_test` tarda siempre unos 4,5 s sin mutar,
   pero en la línea base de esas dos versiones se midió en 0,3 s y su límite
   quedó en 6 s, así que cualquier ejecución algo lenta contaba como `TIME`.
   Se reejecutaron con ese test y un límite de 63 s todos los mutantes que
   había matado por tiempo (107 y 121): 87 y 98 lo pasan y pierden ese kill,
   54 y 58 de ellos pasan a SURVIVED (no los mataba ningún otro test) y los
   demás conservan el kill con el veredicto nuevo (cuelgues reales a los 63 s,
   o `EXC`/`FAIL`). Corregido en el raw (`killMap.csv`, `kill.csv`,
   `summary.csv`, `test_timeouts.csv`, `post_fixes` en `meta.json`), CSV
   regenerado y verificación completa repetida. En los seis proyectos
   regenerados, ningún otro test tiene más de 10 kills `TIME` de diferencia
   con la generación anterior salvo por los mutantes de los operadores
   nuevos. Esa comparación no sirve para libevent y nng, que no tienen una
   generación anterior comparable: en ellos se reejecutaron todos los kills
   (punto 9).
9. **Fiabilidad de los kills** (aws-c-common, libevent y nng; corrección
   posterior sin repetir la mutación, `fiabilidad_de_kills` en `post_fixes`
   de `meta.json`). En la reejecución de la verificación de la generación
   anterior aparecieron 15 mutantes SURVIVED que a veces morían (11 de nng),
   28 no evaluables por un test que fallaba sin mutar (23 de nng) y 2 kills
   que no se repetían. Además, en libevent y nng el 9,1 % y el 7,5 % de los
   mutantes KILLED morían solo por `TIME`, con un límite que casi siempre
   era de 3 s. Se hizo lo siguiente, sobre los checkouts ya compilados:
   - **Tests inestables**: cada test de las 15 versiones se ejecutó 300 veces
     sin mutar (200 con 12 tests en paralelo, como en la generación, y 100 a
     solas). El criterio se fijó antes de ver los datos: un test que falla en
     al menos el 1 % de sus ejecuciones en alguna versión se quita de todas
     las versiones del proyecto. Salen 1 test de libevent y 8 de nng
     (lista y tasas de fallo en §5); en aws-c-common ninguno llega al 1 %.
     Sus kills se borran del raw y los mutantes que solo cubrían esos tests
     salen del dataset (30 de libevent, 6 por versión, y 37 de nng).
   - **Aislamiento de red**: en libevent y nng cada ejecución de un test va
     en su propio espacio de red (`bwrap --unshare-net`, solo con `lo`) y con
     su propio `/tmp` vacío (`--tmpfs /tmp`), salvo los pocos que necesitan la
     red de la máquina (`host_network_tests` en `pmt_overrides.json`:
     resolución de nombres y direcciones comodín). El `/tmp` propio hace falta
     porque los sockets Unix con ruta están en el sistema de ficheros y el
     espacio de red no los separa: `nng.ipc` escucha en
     `/tmp/nng_ipc_test_<puerto>` y `nng.ipcsupp` en `/tmp/ipcsupp_test0`, y
     dos ejecuciones a la vez del mismo test chocaban.
   - **Kills reejecutados**: todos los kills de libevent (248.670 pares test–
     mutante) y de nng (412.157), y los kills `TIME` de aws-c-common (7.901),
     se ejecutaron de nuevo con el aislamiento de red, sin los tests
     excluidos y con un límite de al menos 60 s por test. Cada par se ejecuta
     una vez; si el test pasa, se repite hasta 3 veces y decide la mayoría
     (con empate, pasa). Cada mutante KILLED tiene que conservar al menos un
     test que lo mate en sus 3 ejecuciones.
   - **Alarma de libevent y confirmación con 180 s**: `regress` (tinytest)
     mata cada caso con su propia alarma de 30 s, así que en libevent el
     límite efectivo de 60 s era de 30. La herramienta alarga ahora esa
     alarma por encima del límite del test (`--timeout`). Todos los mutantes
     que tras la reejecución solo morían por `TIME`, en los tres proyectos,
     se confirmaron con un límite de 180 s: un test que los mataba, una vez;
     si pasaba, todos los tests que lo mataban, 3 veces cada uno. Los demás
     kills `TIME` de libevent (de mutantes que también matan otros tests) se
     quedan con el veredicto de la alarma de 30 s, el límite que el propio
     arnés de libevent da a cada caso: no deciden ningún `Status`, pero en
     `KillingTests` puede quedar algún test que con más tiempo pasaría (§5).
   - **Resultado**: en aws-c-common no cambia ningún `Status` (41–56 kills
     `TIME` por versión pasan a `EXC`/`FAIL` y 16–20 a `PASS`, pero esos
     mutantes los matan otros tests). En libevent, 228 mutantes pasan de
     KILLED a SURVIVED (96 por los tests excluidos, 79 con el límite de 60 s
     y 53 con el de 180 s) y en nng, 162 (61, 96 y 5); ninguno pasa de
     SURVIVED a KILLED, porque solo se reejecutaron los kills. Los mutantes
     que mueren solo por `TIME` bajan de 2.096 a 1.800 en libevent (7,9 % de
     los KILLED) y de 1.495 a 1.366 en nng (6,9 %); de los restantes, con el
     límite amplio el test sigue colgado o acaba fallando (las pruebas DNS de
     libevent fallan hacia los 63 s por su propio timeout; las HTTP, a los
     50 s).
   - **Tests de libevent que solo mataban por `TIME`**
     (`dns/tcp_resolve`, `dns/tcp_resolve_pipeline`,
     `dns/tcp_resolve_many_clients`, `http/data_length_constraints`,
     y, en libevent 5, también `dns/tcp_notimpl` y los tres
     `dns/bufferevent_connect_hostname*`): de sus 2.771, 2.787 y 5.423 kills
     `TIME` en libevent 3, 4 y 5, con el límite amplio el 65 %, 65 % y 54 %
     acaban en `FAIL` (el test detecta el error, pero tarda más de 3 s), el
     34 %, 34 % y 46 % siguen colgados a los 60 s (y a los 180 s cuando de
     ellos depende el `Status`) y solo 18, 19 y 31 pasan. Los mutantes que
     solo matan ellos bajan de 145, 145 y 150 a 132, 132 y 136.
   - **Mutantes no deterministas**: los que no tienen un resultado firme
     quedan en `raw/nondeterministic.csv`: KILLED sin ningún test que lo mate
     en todas sus repeticiones, o SURVIVED con algún test que lo mató en
     alguna. La reejecución da 11 en libevent (8 KILLED y 3 SURVIVED), 59 en
     nng (37 y 22) y ninguno en aws-c-common. No forman parte del dataset
     (punto 10).
   - **Mutantes juzgados dos veces** (nng): la reejecución se repartió en
     tandas por posición en la lista de mutantes, y al relanzar algunas
     tandas con listas distintas 4.665 mutantes de nng (112.696 pares) se
     juzgaron dos veces. Al juntar los resultados se quedaba la última
     ejecución de cada par, lo que escondía los casos en que las dos no
     coincidían: 292 pares (0,26 %) de 168 mutantes. Ahora las tandas se
     reparten por `MutantNo` (`MutantNo % k`, sin solapes) y, si un par
     aparece en varios ficheros, cuentan todas sus ejecuciones. Esos 168
     mutantes se repitieron 5 veces más con 60 s (y 3 con 180 s los que
     dependían de un kill `TIME`); con todas las ejecuciones juntas, 2
     SURVIVED de nng 1 y 5 pasan a KILLED (un `STD` que deja una variable sin
     inicializar mata con `EXC` en 8 de 11 ejecuciones) y la lista de no
     deterministas de nng pasa de 45 a 59 mutantes.
   - **Choque de sockets Unix en nng**: con el aislamiento de red, todas las
     ejecuciones usaban la misma franja de puertos (en su propio espacio de
     red no hay con quién chocar), pero `nng.ipc` construye la ruta de su
     socket con el puerto (`/tmp/nng_ipc_test_<puerto>`) y `nng.ipcsupp` usa
     rutas fijas, así que dos ejecuciones a la vez de esos tests chocaban en
     el `/tmp` común. Sin mutar, `nng.ipc` fallaba 112 de 180 veces con 6 en
     paralelo; con un `/tmp` propio por ejecución, ninguna. Un choque solo
     puede convertir un `PASS` en `FAIL`, nunca al revés. Se reejecutaron con
     el `/tmp` propio los 2.533 kills de esos dos tests en nng: el primer
     veredicto pasa de 1.540 `FAIL`, 690 `EXC` y 302 `TIME` a 684, 1.084 y
     752 (el efecto real del mutante), y solo 13 pasan. Ningún `Status` ni la
     lista de no deterministas cambia; cambian los `KillingTests` de 21–30
     filas por versión.
   - Cada par reejecutado queda en `raw/rejudge.csv` (veredicto anterior,
     nuevo y ejecuciones con su duración). `test_timeouts.csv` registra el
     límite con que se juzgó cada test: al menos 60 s, y 180 s en los que
     perdieron algún kill con ese límite. `TestNo` y `MutantNo` no se
     renumeran, así que las filas que quedan se pueden comparar con las de
     la generación anterior. CSV regenerados con `pmt.build_dataset` y
     verificación completa repetida (punto 6).
   - Se repitieron además los 42 mutantes con avisos de la verificación
     anterior de los que hay ejemplo (los 15 SURVIVED no deterministas, 25
     de los 28 no evaluables y los 2 kills no repetidos), 5 veces con cada
     test que los cubre en las condiciones nuevas. Los 15 SURVIVED no
     deterministas pasan todas las veces con todos sus tests, y los 2 KILLED
     conservan un test que los mata las 5 veces. En una primera repetición,
     tres SURVIVED no evaluables de nng 2, 3 y 5 fallaban 1 o 2 de 5 veces
     con `nng.ipc`; era el choque en `/tmp` descrito arriba: repetidos con
     el `/tmp` propio, pasan las 5 veces con todos sus tests. Queda uno de
     libevent 2 que falla 1 o 2 de 5 veces con
     `dns/getaddrinfo_cancel_stress`, un test estable sin mutar: es el
     mutante el que hace el test no determinista (sale del dataset,
     punto 10).
10. **Resultados que dependen del azar, fuera del dataset** (aws-c-common,
   libevent y nng; postprocesado sin ejecutar nada nuevo,
   `resultados_inestables_fuera_del_dataset` en `post_fixes` de
   `meta.json`). El dataset da dos tipos de información, el `Status` de cada
   mutante y qué tests lo matan y cuáles no, y en los dos se quita lo que
   cambia de una ejecución a otra:
   - **Mutantes**: los de `raw/nondeterministic.csv` no tienen fila en los
     CSV. Son 78: 13 de libevent (8 KILLED y 5 SURVIVED) y 65 de nng (37 y
     28). A los 70 de la reejecución de kills (punto 9) se suman 8 SURVIVED
     con algún test que falló solo a veces en las otras pasadas: 7 de la
     muestra de SURVIVED de §5 y uno de libevent 2 (el último caso del
     punto 9).
   - **Pares mutante–test**: un par es inestable si entre todas sus
     ejecuciones con el mutante puesto hay algún `PASS` y algún
     `FAIL`/`EXC`/`TIME`. Se registran en `raw/unstable_pairs.csv`
     (`Project`, `Version`, `MutantNo`, `TestNo`, la lista en la que estaba,
     sus ejecuciones en `rejudge.csv` y las de otras pasadas), y ese test se
     quita de `Tests` y de `KillingTests` o `PassingTests` de ese mutante.
     No se pasa de una lista a la otra.

     | Proyecto | En `KillingTests` | En `PassingTests` | Total |
     |---|---:|---:|---:|
     | aws-c-common | 12 | 17 | 29 |
     | libevent | 104 | 49 | 153 |
     | nng | 1.291 | 555 | 1.846 |
     | **Total** | **1.407** | **621** | **2.028** |

     2.012 salen de `raw/rejudge.csv`; los otros 16 solo se ven con las
     ejecuciones de la verificación (1: `nng.compat_bus` con el mutante 6007
     de nng 5, dos `TIME` y un `PASS`), de la muestra de SURVIVED y de la
     repetición de avisos (15). Un `TIME` cortado antes de lo que tarda ese
     test en pasar no cuenta como resultado distinto: es un límite corto.
   - El resto de mutantes conserva su `Status`: todos los KILLED mantienen al
     menos un test sin ningún `PASS` en sus ejecuciones. `build_dataset` se
     detiene si no es así. Aparte de las 78 filas menos, cambian las listas
     de tests de 990 filas; las demás son idénticas a las de la generación
     anterior, comparadas una a una.
   - El raw (`mutants.log`, `covMap.csv`, `killMap.csv`, `kill.csv`,
     `rejudge.csv`...) sigue siendo lo que se ejecutó, sin quitar nada:
     para reconstruir los CSV desde él hay que aplicar esos dos ficheros,
     como hace `pmt.build_dataset`. `pmt.verify_dataset` comprueba que
     ningún mutante ni par registrado esté en los CSV, que no quede ningún
     par mezclado de `rejudge.csv` sin registrar y que no falte ninguna
     otra fila.

Entorno: Ubuntu 26.04, GCC 15.2, CMake 4.2, Python 3.14, ejecución nativa
(`builder4c/native/`) en un servidor compartido de 64 hilos, con `nice`. Cada
versión registra en `meta.json` el commit de la herramienta con que se generó
(`tool_commit`).

Tiempo: las 29 versiones de libyang, aws-c-common, Catch2, cppcheck, fmt y
SPIRV-Tools se generaron con GCC 15 en 23 tandas paralelas (2026-12-09 22:10
→ 2026-12-11 11:59, ~38 h de reloj). libevent y nng se generaron antes con 5
tandas cada uno (libevent del 2026-12-06 10:31 al 2026-12-08 02:43; nng,
relanzado con el aislamiento de puertos, del 2026-12-07 08:48 al 2026-12-08
08:55), y después se ejecutaron aparte solo los operadores LOR, SOR y ORU de
sus 10 versiones. Cada versión tardó entre 1,1 h (fmt 4) y 42 h (libevent 5,
contando la ejecución añadida); 667 h de cómputo en total (detalle en
`dataset_versions/report.md`).

## 5. Limitaciones conocidas

- **SPIRV-Tools, cobertura medida solo en parte de la suite, sin efecto en
  el dataset**: sus binarios gtest suman entre 53.773 y 57.028 casos por
  versión y en el tope de 4 h se midió la cobertura de unos 17.300–19.100.
  La medición recorre primero los casos cuyo nombre menciona un pase mutado
  y después el resto en el orden de CTest, y en las cinco versiones el tope
  llegó en `test_val_capability`: todo lo no medido es del validador
  (`test_val_*`), que no ejecuta el optimizador (ninguno de los ~14.900 casos
  del validador que sí se midieron cubre el código mutado). Se comprobó
  además, listando los casos con `--gtest_list_tests` en cada versión, que
  los binarios del optimizador están medidos: `test_opt` (2.124 a 2.406
  casos según la versión) y `test_reduce` (72–82) al 100 %, `test_opt_loops`
  (177–189 de 178–191) y el test de línea de comandos de `spirv-opt`. Los
  pocos casos de `test_opt_loops` sin medir y 7 de los 20–21 de
  `test_dominator_analysis` (que no cubre ningún fichero mutado en ninguna
  versión) quedaron sin medir con GCC 15; con GCC 13 se midieron todos y
  ninguno de ellos cubría un mutante que no cubrieran los demás.
- **SPIRV-Tools 1 y 3, 29 tests de bucles fuera del dataset**: 26 casos de
  `FusionLegalTest` y 3 de `FusionPassTest` desreferencian un `unique_ptr`
  vacío en el código de SPIRV-Tools de esas versiones. Con GCC 15 la
  aserción de libstdc++ (ver «Compilación con GCC 15») los aborta sin mutar
  nada, así que son tests rojos y quedan fuera como cualquier test que falla
  en la línea base (comprobado ejecutando los 29 en el build de cobertura
  de SPIRV-Tools 1: los 29 abortan). Como un proceso abortado no escribe su
  cobertura, el descarte se produjo en la medición de cobertura, sin aviso;
  la herramienta avisa ahora de todo test que termina mal durante la
  medición. Con GCC 13 pasaban y cubrían 167 mutantes de cada versión
  (mataban 37, pero todos los mata también otro test, así que ningún
  `Status` cambia). En SPIRV-Tools 6, 8 y 11 el fallo ya está corregido.
- **Sin tipos**: los operadores son textuales; un mutante que no compila se
  descarta, pero algunos mutantes válidos pueden ser equivalentes o
  semánticamente extraños (p. ej. `POS → NEG` sobre un `unsigned`).
- **Mutantes no deterministas**: en C/C++ un mutante puede provocar
  comportamiento indefinido (leer fuera de rango) o una carrera entre hilos y
  hacer fallar un test solo algunas veces. En aws-c-common, libevent y nng,
  los que se han detectado no están en el dataset (§4, punto 10): 13 de
  libevent y 65 de nng, ninguno de aws-c-common. Pero solo se reejecutaron
  los kills: un mutante SURVIVED cuyos tests pasaron en la generación no se
  volvió a ejecutar, así que quedan SURVIVED no deterministas sin detectar.
  Para estimar cuántos, se tomó una muestra
  al azar (semilla fija) de 100 SURVIVED por versión fuera de la lista, 500
  por proyecto, y se ejecutó 3 veces cada test que los cubre (≈151.000
  ejecuciones, límite de 60 s, aislamiento de red y `/tmp`); los pares con
  algún fallo se repitieron 20 veces más. Con un fallo atribuible al mutante
  salen 0 de 500 en aws-c-common (IC 95 % de Wilson: 0–0,8 %), 1 de 500 en
  libevent (0,2 %; 0,04–1,1 %) y 5 de 500 en nng (1,0 %; 0,4–2,3 %), es
  decir, del orden de 0, 40 y 110 SURVIVED no deterministas sin señalar en
  cada proyecto (≈8.000, 21.000 y 10.700 SURVIVED). Son carreras que el
  mutante introduce (fallos en el 10–60 % de las ejecuciones de tests que
  no fallan en 300 ejecuciones sin mutar) y un caso de comportamiento
  indefinido: en nng 4, `if (rv == 0)` → `if (rv == 1)` en
  `pub0_sock_get_sendfd` devuelve éxito sin escribir el descriptor y el
  test lee una variable sin inicializar (falla en 16 de 23 ejecuciones; el
  mismo mutante es KILLED en nng 1 y 2 y SURVIVED en 3–5). Fuera de ese
  recuento quedan un fallo de `ws empty host`, que también falla sin mutar
  (2 de 300), y un mutante de libevent 1 cuyo test tarda 100 s y pasa, que
  es SURVIVED por el criterio de 180 s del punto 9. Los 6 mutantes
  detectados en la muestra y el de `ws empty host` están entre los
  excluidos. Lo mismo vale para los pares: los kills de mutantes con varios
  `KillingTests` que fallaron en la primera repetición no siempre se
  volvieron a ejecutar, así que puede quedar algún par inestable que no se
  haya visto pasar. En los demás proyectos el
  `Status` es el observado en la ejecución; la reejecución de la
  verificación los señala como avisos.
- **libevent, kills `TIME` con la alarma de 30 s**: el arnés de libevent
  (tinytest) da 30 s a cada caso. Los kills `TIME` de mutantes que también
  matan otros tests se juzgaron con ese límite y no con 180 s (§4, punto 9);
  no deciden ningún `Status`, pero en la confirmación con 180 s de los
  mutantes que solo morían por tiempo, entre el 2 % y el 7 % de esos tests (según la versión) acabó pasando,
  así que en `KillingTests` de libevent puede haber una proporción parecida
  de kills `TIME` que con más tiempo serían `PASS`.
- **Tests excluidos por inestables** (libevent y nng): tests que fallan sin
  mutar en al menos el 1 % de 300 ejecuciones en alguna versión (§4,
  punto 9); se quitan de las cinco versiones del proyecto. Fallos sin mutar
  en cada versión:
  - libevent: `test-ratelim__group_lim` (v1 8/300, v2 12/300).
  - nng: `nng.httpserver` (v1 170, v2 74, v3 96, v4 92, v5 101),
    `ws_test/ws wild card port` (v2 40), `nng.compat_reqrep` (v1 9),
    `sockfd_test/socket close pending` (v3 5, v4 5, v5 3), `nng.pipe` (v1 1,
    v2 2, v3 2, v4 4, v5 2), `nng.compat_device` (v3 1, v4 3), `nng.ws`
    (v4 3) y `sockfd_test/socket accept` (v3 3, v5 3).

  El motivo de cada uno queda en `unstable_tests` de
  `projects_v1/<p>/pmt_overrides.json` y en `post_fixes` de `meta.json`.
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

Respecto a la del 2026-12-21 (39 versiones de 8 proyectos, 230.486
mutantes), sin ejecutar nada nuevo:

- Salen del dataset los 78 mutantes no deterministas (13 de libevent y 65 de
  nng; 45 estaban como KILLED y 33 como SURVIVED) y 2.028 pares
  mutante–test inestables de aws-c-common, libevent y nng (§4, punto 10).
  Las 24 versiones de los otros cinco proyectos no cambian.
- Fichero nuevo `raw/unstable_pairs.csv`; `raw/nondeterministic.csv` pasa de
  70 a 78 mutantes. El resto del raw no cambia.

La del 2026-12-21, respecto a la del 2026-12-12 (39 versiones de 8 proyectos, 230.553
mutantes), de la que se conservan sin cambios las 24 versiones de libyang,
Catch2, cppcheck, fmt y SPIRV-Tools:

- Kills de aws-c-common, libevent y nng reejecutados (§4, punto 9), sin
  repetir la mutación: 390 mutantes pasan de KILLED a SURVIVED (228 de
  libevent y 162 de nng; ninguno en aws-c-common), 70 quedan marcados como no
  deterministas en `raw/nondeterministic.csv` y salen 41 tests inestables
  (5 de libevent y 36 de nng, contando cada versión) y los 67 mutantes que
  solo cubrían esos tests. `TestNo` y `MutantNo` no cambian.
- Aislamiento de red y de `/tmp` por test en libevent y nng, y alarma de tinytest
  alargada por encima del límite del test en libevent (§4, punto 9).
- La verificación de esas 15 versiones se repitió entera, con una muestra
  mayor (40 + 40 por versión; 60 + 60 en nng).
- `DATASET.md` explica por qué falta EVR (§2).

Respecto a la del 2026-12-08 (39 versiones de 8 proyectos, 225.569
mutantes), que se sustituyó entera:

- Tres operadores nuevos de Major: LOR (`&`, `|`, `^` entre sí), SOR
  (`<<` ↔ `>>`) y ORU (`-x`, `~x`, `+x` entre sí), con 3.961, 547 y 397
  mutantes. En libyang, aws-c-common, Catch2, cppcheck, fmt y SPIRV-Tools
  salen de la regeneración completa; en libevent y nng se ejecutaron solo
  esos tres operadores y sus mutantes se añadieron al raw ya publicado
  (`appended` en `meta.json`; las filas anteriores no cambian).
- libyang, aws-c-common, Catch2, cppcheck, fmt y SPIRV-Tools regenerados
  con GCC 15.2 (antes GCC 13). Con los operadores de antes, el conjunto de
  mutantes casi no cambia (51 de unos 152.000 solo existen con GCC 13 y 130
  solo con GCC 15, por diferencias de lo que compila: 38 y 46 en cppcheck
  16 y 20, 14 de Catch2_5...) y 430 cambian de `Status` (191 KILLED →
  SURVIVED y 239 SURVIVED → KILLED; como mucho 41 por versión, en cppcheck
  16, 24 y 28), por mutantes no deterministas y por tests que dependen de
  tiempos. Tests: aws-c-common_1 pierde 2 (`test_memtrace_stacks` y
  `test_stack_trace_decoding`, rojos en la línea base con GCC 15), fmt 10,
  13 y 14 ganan 1 (`StrongEnum`, que ahora cubre código mutado) y SPIRV-Tools
  1 y 3 pierden 29, que con GCC 15 abortan sin mutar (§5). Por lo demás,
  los tests que cubren cada mutante solo cambian en los que tocan de paso
  `hash_table`/`array_list` de aws-c-common (asignadores con hilos, trazas de
  memoria, logging), cuya cobertura varía de una ejecución a otra.
- Límite de tiempo corregido en aws-c-common 3 y 5 (§4, punto 8): 54 y 58
  mutantes que solo mataba `rw_lock_is_actually_rw_lock_test` por un límite
  de 6 s pasan a SURVIVED.
- Los 25 tests de libevent que no tenían `TestMethodCode` (5 por versión)
  lo tienen ahora (§4, punto 7): todos los tests del dataset tienen su
  código.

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
