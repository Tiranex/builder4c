# CLAUDE.md — Dataset PMT para C++ (builder4c)

## Objetivo

Replicar en C++ el dataset de **Predictive Mutation Testing (PMT)** que se
genera en Java con la herramienta **Major**, tomando como oráculo el ejemplo
real incluido en el repo:

- Entrada raw (Major): `Csv_1_fixed_mutations/Csv_1_fixed/`
  (`mutants.log`, `testMap.csv`, `covMap.csv`, `killMap.csv`, `kill.csv`, `summary.csv`)
- Salida objetivo: `Csv_1_results/Csv_1_results.csv` (19 columnas, una fila
  por mutante) y `Csv_1_results/Csv_1_test_map.csv` (`TestMethod,TestMethodCode`)

## Qué se ha construido

Todo el pipeline vive en `builder4c/pmt/` (Python 3, solo librería estándar,
ejecutable en el dev container o en WSL Debian):

| Módulo | Función |
|---|---|
| `major_format.py` | E/S exacta de los ficheros raw estilo Major |
| `source_extract.py` | Extracción de métodos/funciones (Java y C++) + tokenizador PMT |
| `dataset.py` + `build_dataset.py` | Procesado intermedio → `_results.csv` + `_test_map.csv` |
| `cpp_mutator.py` | Operadores de Major sobre C++: ROR, AOR, COR, LVR, STD |
| `coverage_gcov.py` | Matriz test↔línea real con gcov (equivale a covMap) |
| `mutation_runner.py` | "Major para C++": genera/compila/ejecuta mutantes y emite el raw |
| `validate_reference.py` | Verificación automática contra el dataset Java publicado |

Proyecto de demostración C++ en `builder4c/demo/demo___mathlib/`
(lib + tests con granularidad JUnit: cada test se lista y ejecuta por nombre).

Documentación de uso: `builder4c/pmt/README.md`.

## Ingeniería inversa del formato (validada)

Reglas confirmadas ejecutando `pmt.validate_reference` contra las 194 filas
del dataset Java de referencia — **todas las columnas derivables coinciden al
100 %**:

- `Status`: `KILLED`/`SURVIVED`; `Label`: 1/0.
- Un mutante genera fila solo si está **cubierto** (covMap) y tiene método.
- `Tests = KillingTests + PassingTests` (concatenación literal).
- `PassingTests` = tests que cubren y no matan.
- `SrcMethodKey = {Clase}_{líneaFirma}_{últimaLíneaContenido}`;
  `MutSrcLineNo = Line − líneaFirma`.
- `SrcLines`/`TestMethodCode`: `repr()` de la lista de líneas del método
  **sin indentación y sin la llave de cierre**.
- `BeforePMT`/`AfterPMT`: tokens separados por `", "` con coma final
  (p. ej. `c, ==, '\n',`). Caso especial STD: `After = "NOOP"`,
  `AfterPMT = "<noop>,"`.
- `MatchingIdx`: siempre vacío en la referencia.
- Si la extracción de código de un método/test falla, la fila se descarta
  (así se explican las 194 de 612 filas de la referencia y los 52 de 54 tests).

Divergencias conocidas (documentadas en `pmt/README.md`): orden interno de
`PassingTests` (artefacto de ejecución de Major, con ciclos entre filas → no
derivable del raw; nosotros ordenamos por TestNo) y los truncamientos del
extractor Java original, que no se reproducen.

## Equivalencias Java → C++

| Java (Major) | C++ (pmt) |
|---|---|
| `org.paquete.Clase` | ruta del fichero: `src.calculator` |
| Test `Clase[método]` | `tests.test_calculator[test_x]` |
| Cobertura de Major | gcov (`--coverage`) ejecutando cada test por separado |
| Kill `FAIL` / `EXC` / `TIME` | exit≠0 / muerte por señal (abort, SIGFPE…) / timeout |
| Mutante no tipable (no se genera) | mutante que no compila (se descarta) |

## Cómo ejecutar

En Linux (dev container, WSL o el contenedor `builder4c/docker/`), desde
`builder4c/`:

```bash
# mutación completa del proyecto demo → raw estilo Major
python3 -m pmt.mutation_runner --config demo/demo___mathlib/mutation.json \
    --out demo/out/Demo_1/raw

# dataset final (mismo esquema que el de Java)
python3 -m pmt.build_dataset --input demo/out/Demo_1/raw \
    --project Demo --version 1 --language cpp \
    --src-root demo/demo___mathlib --out demo/out/Demo_1

# validación del pipeline contra la referencia Java (datos solo en local)
python3 -m pmt.validate_reference --raw ../Csv_1_fixed_mutations/Csv_1_fixed \
    --ref-results ../Csv_1_results/Csv_1_results.csv \
    --ref-test-map ../Csv_1_results/Csv_1_test_map.csv
```

Batch acotado en Docker y fusión (`dataset/` se copia desde `out_batch_docker/`):

```bash
./docker/run_batch.sh --project-budget 1500 --max-mutants 60 --only nanomsg___nng
python3 -m pmt.merge_datasets --out out_batch_docker
```

## Estado / progreso

- [x] **Repo publicable (2026-09-09)**: `builder4c/` (código `pmt/`,
      `projects_v1/`, `docker/`, `demo/`, guía) pasa a versionarse. El
      dataset final vive en **`dataset/`** (CSV concatenados, `report.md/json`
      y `projects/<P>_1/` con CSV + `raw/` por proyecto; ~2,4 MB) pero
      **se mantiene fuera de git** (`dataset/` en `.gitignore`, desde el
      2026-09-13); se regenera con el batch + `merge_datasets`. Siguen
      fuera también: datos Java de referencia `Csv_1_*` (no se
      redistribuyen), `defects4c/`, salidas `builder4c/out_*`,
      `builder4c/demo/out/`, logs y `anotaciones_*.yaml`. `.gitattributes`
      normaliza a LF; `pyproject.toml` sin dependencias, `uv.lock`
      regenerado; README raíz reescrito. El 2026-09-13 se eliminó el legado
      de la fase Defects4C (`cmake_builder.py`, `install_deps.sh`,
      `examples_usage.sh`, plantillas `.jinja`, `format_commit.py`,
      `bugs_list_new.json`): `projects_v1/` solo conserva `project.json` y
      `pmt_overrides.json`.
      Regla vigente: **nunca `git push`**; el usuario decide el commit.
- [x] Parser del raw Major + generador del dataset con el esquema exacto.
- [x] Validación contra la referencia Java: OK (194/194 filas, columnas
      derivables idénticas; ver arriba).
- [x] Motor de mutación C++ (ROR/AOR/COR/LVR/STD) con filtro de compilación.
- [x] Cobertura real por test con gcov → covMap.
- [x] Demo end-to-end en WSL Debian (ver resultados abajo).
- [x] Soporte para proyectos reales CMake/ctest en el runner (modo ctest:
      `-R` anclado, kills EXC/TIME desde los marcadores de ctest, descarte de
      tests rojos en línea base, deadline global y presupuesto por mutante).
- [x] Batch sobre los 17 proyectos de `projects_v1` (`pmt/batch_projects.py`):
      clone→configure→build→tests→mutación acotada→dataset, con verificación
      de que los ficheros mutados forman parte del build
      (compile_commands.json).
- [x] Primer intento de batch en WSL cancelado (v1, sin cobertura; el
      montaje /mnt/c no permitía crear directorios). Resultado v1 de
      `aws-c-common` (salida ya borrada): 36/36 vivos, porque covMap
      asumía que los 20 primeros tests cubrían todo.
- [x] **Cobertura gcov real en el batch (v2, 2026-09-02)**: segundo build
      instrumentado (`--coverage`), `gcov --json-format` por test
      (`coverage_gcov.collect_coverage_json`, funciona con objetos anidados
      de CMake y con cabeceras); el runner usa solo tests que cubren las
      fuentes, genera mutantes solo en líneas cubiertas y muestrea
      uniformemente hasta `MAX_MUTANTS` (100). aws-c-common: 31 mutantes,
      27 muertos, 4 vivos.
- [x] **Ejecución en Docker** (`builder4c/docker/`): imagen ubuntu:24.04 con
      las dependencias de la guía; `docker/run_batch.sh` lanza el batch
      desatendido (volumen `pmt_work` para clones/builds, resultados en
      `builder4c/out_batch_docker/`). Git necesita `http.version=HTTP/1.1`
      dentro de Docker Desktop. Validación contra la referencia Java y demo
      repetidas en el contenedor: OK.
- [x] `pmt/merge_datasets.py` concatena los CSV de todos los proyectos en
      `pmt_dataset_results.csv` + `pmt_dataset_test_map.csv`.
- [x] Batch en Docker (2026-09-02, **cancelado** al llegar a
      SOCI, 12/25). Resultados en `builder4c/out_batch_docker/`:
      **7 proyectos OK, 304 filas** (147 KILLED / 157 SURVIVED; ROR 94,
      STD 93, LVR 65, AOR 40, COR 12) concatenadas en
      `pmt_dataset_results.csv` + `pmt_dataset_test_map.csv` (97 tests).
      Por proyecto: nng 78, aws-c-common 66, libevent 62, uncrustify 60,
      libzmq 17, cpp-sort 14, CLI11 7. Detalle en `report.md`.
      Fallos corregidos pero **pendientes de relanzar** con
      `./docker/run_batch.sh --only ...` (overrides en
      `projects_v1/<p>/pmt_overrides.json`, ver GUIA §10): rapidcheck
      (Catch2+glibc), libyang (tests solo en Debug), entt (cabeceras en
      `src/`), SPIRV-Tools (`git-sync-deps`). Sin procesar: SOCI, cppcheck,
      rocksdb, dynamorio, arrow, llvm y los 8 extra (Catch2, zstd, fmt,
      spdlog, googletest, leveldb, json, simdjson).
- [x] Bug corregido: firmas C++ con `::` rompían el formato `:` de
      `mutants.log` (escritor sanea `::`→`.`; parser tolerante para raws
      antiguos; validación Java sigue OK).
- [x] `batch_projects.py`: opciones `--project-budget S` (tope total por
      proyecto; acota clone/configure/build, build de cobertura ≤ ½ del
      restante, medición ≤ ⅓, mutación el resto) y `--max-mutants N`; el
      detalle del reporte ya no rompe la tabla markdown. `run_batch.sh` las
      reenvía.
- [x] **Segunda tanda (2026-09-09)** en Docker, 3 contenedores en paralelo
      (`--out out_run2_{a,b,c}`, luego fusionados en `out_batch_docker/`),
      `--project-budget 1500 --max-mutants 60`, ~1 h de reloj en total.
      OK: libyang 49 filas, Catch2 41 (override
      `-DCATCH_DEVELOPMENT_BUILD=ON` para que existan tests), fmt 40,
      leveldb 36, entt 16, SOCI 12, googletest 2, json 1 (cabecera incluida
      por toda la suite: un mutante ≈ recompilar todos los tests). Fallos
      documentados en `dataset/report.md`: rapidcheck y spdlog (ningún test
      cubre las fuentes elegidas), zstd (su único test que cubre,
      `playTests`, supera los 25 s y se descarta en línea base),
      SPIRV-Tools (configure; `git-sync-deps` no se ha reintentado).
      **Dataset total: 501 filas de 15 proyectos** (248 KILLED / 253
      SURVIVED; ROR 166, STD 150, LVR 95, AOR 63, COR 27), 177 tests.
      Sin procesar por coste: cppcheck, rocksdb, dynamorio, arrow, llvm,
      simdjson.
- [ ] libevent sale con 4/62 muertos porque sus tests `regress__*` superan
      los 25 s de `CTEST_TIMEOUT` y se descartan en línea base; relanzarlo
      exige subir también `MUTANT_BUDGET`/`MUTATION_DEADLINE`.
- [ ] `TestMethodCode` queda vacío (`[]`) para tests de ctest: no hay
      mapeo test→función fuente en proyectos reales (solo en la demo).
- [ ] Ampliar el dataset: relanzar json/googletest/SOCI con más presupuesto
      (`--project-budget 3600`), zstd con `ctest_timeout` alto en
      `pmt_overrides.json`, y los proyectos grandes con `--only`.
- [ ] Integración opcional con mull (`mull-runner`) como motor alternativo.
- [x] **Varias versiones por proyecto (cross-version, 2026-10-02)**:
      `projects_v1/<p>/versions.json` (id, commit, fecha, etiqueta,
      overrides por versión) para libyang (bugs 8/10/13/15 de Defects4C;
      1–7 no sirven: libyang 1.x o faltan los ficheros), aws-c-common
      (v0.9.0, v0.10.0, v0.12.0, commit actual, v1.0.0) y Catch2 (v3.1.0,
      v3.4.0, v3.7.0, v3.10.0, commit actual). `batch_projects --version ID
      / --all-versions`: checkout y builds por versión en
      `/pmt_work/<p>@<id>`, salida `<P>_<id>/`; corregido que al reutilizar
      un checkout no se cambiaba al commit pedido. `merge_datasets` /
      `publish_dataset` recogen todas las versiones (concatenados con
      `Project,Version` delante). Probado con `--smoke` en las 14 versiones
      + `verify_dataset --replay 2` (todas OK) + `publish_dataset` de prueba
      (`out_smoke_ver_*`, `out_smoke_pub`). Catch2 v3.1.0 necesita
      `-include cstdint` con GCC 13 (override de esa versión).
- [x] **Ejecución nativa en servidor (2026-10-06)**: `builder4c/native/`
      (`build_deps.sh` compila cmocka/pcre2/shim sin sudo en `~/pmt/deps`;
      `run_versions.sh` hace batch → verify `--replay 20` → snapshot → borra
      el work de cada versión; `launch_when_idle.sh` espera load5 < 25 y
      lanza 7 tandas con `nice`). `PMT_BUILD_JOBS` limita ninja;
      `verify_dataset` respeta `PMT_CMOCKA_PRELOAD`. Se ejecuta en un
      servidor compartido (64 hilos) con el código en `~/pmt/builder4c`.
- [x] **Dataset de versiones (2026-10-06)** en `dataset_versions/` (fuera de
      git, ~334 MB): 14 versiones, 11.707 mutantes (6.481 KILLED / 5.226
      SURVIVED), 6.461 tests con código; las 14 `verify_dataset --replay 20`
      OK (2 avisos de mutantes no deterministas por comportamiento
      indefinido). ~1,6 h de reloj con 14 tandas en paralelo. Una primera
      ejecución se descartó: con apport cada crash tardaba ~1,15 s y parte
      de los EXC salían TIME (corregido con `docker/nodump.c`). Rutas del
      servidor reescritas a `/pmt_work/` y `/work/builder4c/` como en Docker.
      README y `verification.md` generados a partir de los datos.
- [x] **Mejoras de fidelidad y dataset completo sin muestreo (2026-11-29)**:
      extractor con brace-stack (bloques de macro dentro de funciones no son
      funciones; clase C++ y tipos normalizados en `Method`, `::` conservado
      en `mutants.log`); variantes de Major que faltaban (LVR 0/POS/NEG, COR
      de condición simple con la convención TRUE↔`After=false` del dataset
      Java, STD `<INC>/<DEC>`); `Before/After` con el espaciado del fuente;
      tests UTEST definidos en otro fichero del binario (libyang) y
      `REGISTER_TEST_CASE` de Catch2; nombre de test `<fichero>.<caso>`
      (`pmt/test_naming.py`, `CtestId` en el sidecar); `meta.json` con
      candidatos, descartes por compilación y por presupuesto, `partial` y
      `tool_commit`; `verify_dataset` comprueba `main()`, ventanas de método,
      `Method` vs `mutants.log` y ejecuciones parciales. 67 tests en
      `tests_pmt/`. Relanzadas las 14 versiones sin `max_mutants` (8 tandas,
      ~10 h de reloj, código en 5c39d1c): **51.246 mutantes** (30.227 KILLED /
      21.019 SURVIVED) de 73.901 candidatos (22.174 no compilan, 23 fuera de
      presupuesto, 458 ROR relacionales sobre `NULL` quitados después: Major
      con referencias solo genera `== → FALSE`/`!= → TRUE`, regla ya aplicada
      en `cpp_mutator`), 6.461 tests con código; las 14 `verify_dataset
      --replay 20` OK (estática repetida en local tras el filtrado). `dataset_versions/` (~1,3 GB) sustituido; el anterior queda en
      `dataset_versions.zip`. Documentación en `DATASET.md` (raíz, copiado
      también dentro del dataset).
- [x] **Segunda revisión (2026-11-30)**: N1 corregido (constructores con
      lista de inicialización: la ventana empezaba en el último inicializador;
      `_ctor_init_colon` en `source_extract`, miembros `m{}` no abren bloque);
      Catch2 reconstruido desde el raw sin reejecutar (782 mutantes con
      `Method`/ventana nuevos, `mutants.log` actualizado) y comprobación nueva
      `ventana_en_lista_de_inicializacion` en `verify_dataset`. Hallados dos
      problemas que exigen regenerar: (1) build de mutación en Release
      (`NDEBUG`) y cobertura en Debug → 3.834 mutantes en líneas de
      `assert`/`AWS_PRECONDITION`/`AWS_ASSERT` siempre SURVIVED (equivalentes);
      ahora `mutation_build_type` (Debug por defecto); (2) libyang sin
      `<stdbool.h>`: toda variante `true`/`false` no compilaba (~2.250
      faltan; solo quedaban las de `assert`); ahora `bool_literals: ["1","0"]`
      en su `pmt_overrides.json`. Pendiente: relanzar las 14 versiones y
      añadir 3 proyectos más (objetivo ~6 proyectos, ~28 versiones, ~100K
      mutantes, alguno grande; criterios: CTest, versiones separadas que
      compilen con los mismos ficheros, idealmente en Defects4C).
- [x] **Dataset v3 (2026-12-03)**: 29 versiones de 6 proyectos, **107.658
      mutantes** (69.768 KILLED / 37.890 SURVIVED), 16.386 tests todos con
      código; las 29 `verify_dataset` OK (replay 20: 1.156 de 1.160 evaluables, todos reproducen; 4 con un test dependiente de tiempos rojo sin mutar) y
      ninguna parcial. Proyectos nuevos de Defects4C: cppcheck (16, 20, 24,
      28, 31; expansión `testrunner TestX::caso`), fmt (4, 7, 10, 13, 14) y
      SPIRV-Tools (1, 3, 6, 8, 11). GCC 13: cppcheck 16/20/24 con
      `-DNO_UNIX_SIGNAL_HANDLING` (+`-include limits` en 16), SPIRV con
      `-Wno-error=maybe-uninitialized` y `'rU'`→`'r'` en
      `update_build_version.py`. Primera pasada en 22 tandas (~29 h, código
      ddedab5); libyang 10/15 y SPIRV 8/11 agotaron el tope y se relanzaron
      completos con 24 h / 48 h (9ccfd7e, ~21 h). Después, sin repetir la
      mutación (`pmt.fix_raw`, `post_fixes` en `meta.json`): especializaciones
      de plantilla en el calificador (fmt `cache_accessor<float>`), test gtest
      repetido fusionado (SPIRV 6/8/11), `TEST_P` instanciados enlazados a su
      código (~700 por versión de SPIRV; antes caían en `tools/opt/opt.cpp`
      por `exe_stem`) y nombres de caso completos con `/` (Catch2, SPIRV).
      Commits 2da3bfb y 6b894f2. SPIRV: la cobertura se corta a las 4 h y
      solo se miden ~20–23K de ~54–57K casos gtest (prioridad por nombre);
      documentado como limitación. Montaje: `final_v3/` en el servidor →
      `publish_dataset` → `dataset_v3/` (scripts de un solo uso fuera del
      repo: `finalize3.py`, `apply_fixes.sh`, `relink.sh`). Documentación en
      `DATASET.md` (incluye cambios respecto a la generación anterior).
- [x] **Tercera revisión y dataset v4 (2026-12-05)**: cppcheck regenerado con
      13 ficheros (los 10 de antes + `checkother`, `checkclass`, `checkstl`;
      el núcleo `tokenize`/`valueflow`/... se descarta porque lo ejecuta toda
      la suite), tope 72 h, código 52e3dcd, 5 tandas ~33 h: **73.533
      mutantes** (13.180–16.416 por versión), las 5 verify OK y replay 20/20.
      **Total: 153.844 mutantes** (99.698 KILLED / 54.146 SURVIVED), 19.623
      tests. SPIRV-Tools comprobado con `--gtest_list_tests`: `test_opt`,
      `test_opt_loops`, `test_reduce` y `test_dominator_analysis` medidos al
      100 % en las 5 versiones; lo no medido es solo del validador.
      `DATASET.md` con sección de criterios de selección de ficheros,
      reejecución 1.156/1.160 (4 SURVIVED de aws-c-common 4/5 no evaluables:
      test dependiente de tiempos rojo sin mutar) y `from` de COR en
      literales. `publish_dataset` toma los tests del `meta.json` (report.md
      de SPIRV 6/8/11) y republica versiones ya publicadas; el dataset v4 se
      montó en local (24 versiones de v3 + 5 de cppcheck). El anterior queda
      en `dataset_versions_2026-12-03.zip`.
- [x] **Dataset v5 (2026-12-08)**: libevent y nng, 5 versiones cada uno.
      Modos de expansión nuevos `tinytest` (libevent `regress grupo/caso`,
      backend `timerfd_EPOLL`, tablas `testcase_t` leídas tras `gcc -E -P`) y
      `nuts` (nng, `<exe> "<caso>"`), ENVIRONMENT de ctest en sub-tests,
      `--probe-mutants N` (sondeo de coste). libevent 2.1.8 sustituida por
      2.1.10 (no enlaza con glibc ≥ 2.36); en nng fuera las pruebas de estrés
      de duración fija, los tests de `nngcat` y `httpclient`. 12 tests en
      paralelo por mutante y tope de 96 h. Una primera generación de nng dio
      falsos KILLED por **choques de puertos** entre tandas (tests antiguos con
      `-p TEST_PORT` fijo, 9 de 10 copias simultáneas de `nng.tcp` fallan): se
      descartó y se relanzó con `port_isolation` (`pmt/port_slots.py`, franja
      de puertos por ejecución con `flock`; código 900aa07). AppArmor del
      servidor impide `unshare` sin root. libevent se generó con ca43279
      (`tool_commit` corregido a mano en sus `meta.json`: `TOOL_COMMIT` se
      cambió con las tandas en marcha). Resultado: libevent 41.912 mutantes,
      nng 29.813; las 10 verify OK. **Total: 225.569 mutantes** (141.057
      KILLED / 84.512 SURVIVED), 39 versiones de 8 proyectos, 22.938 tests
      (25 de libevent sin `TestMethodCode`: el extractor no reconoce
      `http_basic_test` por la firma partida con `\` ni las funciones de
      `regress.c` tras un `#ifdef` con paréntesis desequilibrados);
      reejecución 1.546/1.560 evaluables, todos reproducen. Montado en local
      con `publish_dataset` (29 versiones de v4 + 10 nuevas); el anterior queda
      en `dataset_versions_2026-12-05.zip`.
- [x] **Dataset v6 (2026-12-12)**: servidor actualizado a Ubuntu 26.04
      (GCC 15.2, CMake 4.2, Python 3.14). Operadores nuevos LOR (`& | ^`),
      SOR (`<< >>`) y ORU (`-x ~x +x`), `--operators` en el runner y
      `pmt.append_raw` (commit d13161c). Los 6 primeros proyectos regenerados
      enteros con GCC 15 y los 8 operadores (23 tandas, ~38 h); en libevent y
      nng solo los 3 operadores nuevos, añadidos a su raw (`appended` en
      `meta.json`, `verification_merged/appended`). Ajustes GCC 15: cppcheck
      24 `-include cstdint`, SPIRV `-include cstdint`, libyang
      `-Wno-error=incompatible-pointer-types`. Hallado y corregido sin
      repetir la mutación: en aws-c-common 3 y 5 la línea base midió
      `rw_lock_is_actually_rw_lock_test` en 0,3 s (tarda ~4,5 s) → límite 6 s
      y 54/58 falsos KILLED por TIME; reejecutados con 63 s los mutantes que
      mataba por tiempo (script de un solo uso `rejudge_time.py`, fuera del
      repo), raw corregido (`post_fixes`), CSV regenerados (solo
      `results.csv`/`meta.json`: reconstruir `test_map` desde
      `source_snapshot` pierde 15 tests de macros) y verify completa repetida.
      **Total: 230.553 mutantes** (144.499 KILLED / 86.054 SURVIVED), 22.881
      tests, todos con código (los 25 de libevent sin código se arreglaron
      en el extractor, bdc3a52: ramas de `#if` con paréntesis
      desequilibrados y firmas con `\`; `test_map` regenerado desde
      `source_snapshot` con `results.csv` idéntico, `post_fixes`
      `codigo_de_tests`, también en `out_v6/merged`); LOR 3.961, SOR 547, ORU 397; las 39 verify
      OK, reejecución 1.931/1.959 evaluables, todos reproducen. GCC 13 vs 15
      con los operadores antiguos: 430 cambios de `Status` de ~152K; SPIRV 1
      y 3 pierden 29 tests de bucles: GCC 15 activa `_GLIBCXX_ASSERTIONS`
      en builds sin optimización y abortan sin mutar (`unique_ptr` vacío en
      el propio SPIRV; diagnosticado reconstruyendo SPIRV 1 en el servidor),
      así que son tests rojos; un proceso abortado no escribe `.gcda` y el
      descarte fue silencioso: `coverage_gcov` avisa ahora del código de
      salida ≠ 0 en la cobertura. Ningún `Status` afectado. Comprobado
      además, test a test, que la cobertura con GCC 15 solo cambia ahí
      (el resto es ruido de `hash_table`/`array_list` en aws-c-common).
      Montado en local con `publish_dataset` → `dataset_versions/`; el
      anterior queda en
      `dataset_versions_2026-12-08.zip`.
- [x] **Dataset v7: fiabilidad de los kills (2026-12-21)**, sin repetir la
      mutación, en aws-c-common, libevent y nng (`pmt.rejudge`,
      `pmt.apply_rejudge`, `post_fixes` `fiabilidad_de_kills`): tests
      inestables (300 ejecuciones sin mutar, criterio ≥ 1 % en alguna
      versión → `unstable_tests`; 1 de libevent, 8 de nng), todos los kills
      de libevent/nng y los `TIME` de aws reejecutados con ≥ 60 s y
      aislamiento de red y de `/tmp` (`bwrap --unshare-net --tmpfs /tmp`),
      alarma de tinytest alargada (`--timeout`), mutantes solo-`TIME`
      confirmados con 180 s, `raw/nondeterministic.csv` y `raw/rejudge.csv`.
      **230.486 mutantes** (144.063 KILLED / 86.423 SURVIVED), 22.840 tests;
      KILLED→SURVIVED: libevent 228, nng 162, aws 0; no deterministas 11 + 59.
      Verificación de las 15 versiones repetida (40+40; 60+60 en nng): 2.360
      evaluables de 2.360, todos reproducen. Dos fallos hallados al verificar
      y corregidos: tandas solapadas (`take_shard` ahora por `MutantNo % k`;
      `apply_rejudge` suma las ejecuciones de un par repetido y tiene
      `--replace`) y choque de sockets Unix de `nng.ipc`/`ipcsupp` en el
      `/tmp` común (sin mutar 112/180 fallos; con `/tmp` propio 0/180).
      Trampa: en el servidor `~/pmt/v7/pmt` era una copia, no un enlace a
      `cod/pmt`; comprobar siempre qué módulo importa Python. `DATASET.md`
      §4.9; el v6 queda en `dataset_versions_2026-12-12.zip` y el v7 también
      en `dataset_versions_2026-12-21.zip`. Código de la corrección en
      75869ad (`tool_commit` de `fiabilidad_de_kills` en los `meta.json`).
      Muestra de SURVIVED (100 por versión, 3 ejecuciones de cada test que
      cubre, pares con fallo ×20): no deterministas sin señalar 0/500 aws,
      1/500 libevent, 5/500 nng (`DATASET.md` §5; resultados en
      `builder4c/out_v7/res/surv/`); esos mutantes no se cambiaron.
- [x] **Dataset v8: solo resultados firmes (2026-12-22)**, postprocesado sin
      ejecutar nada (`pmt.unstable_pairs`, `post_fixes`
      `resultados_inestables_fuera_del_dataset`): `build_dataset` no da fila a
      los mutantes de `raw/nondeterministic.csv` (78: los 70 de v7 y 8
      SURVIVED vistos en la muestra y en la repetición de avisos) y quita los
      2.028 pares mutante–test con ejecuciones mezcladas de
      `raw/unstable_pairs.csv` (1.407 de `KillingTests`, 621 de
      `PassingTests`; 16 solo se ven fuera de `rejudge.csv`). El raw no
      cambia. **230.408 mutantes** (144.018 KILLED / 86.390 SURVIVED); las
      filas que quedan, comparadas una a una con v7, solo cambian en los pares
      quitados (990). `verify_dataset` comprueba lo anterior y que no falte
      ninguna fila; las 39 OK (estática). `DATASET.md` §4.10. El v7 queda en
      `dataset_versions_2026-12-21.zip`.
- [x] **abseil-cpp y yaml-cpp (2026-12-23)**, 5 versiones cada uno, generados
      por partes (`--shard`, `pmt.merge_shards`) en el servidor: **77.189
      mutantes** (abseil 58.538: 43.075 KILLED / 15.463 SURVIVED; yaml-cpp
      18.651: 12.997 / 5.654). **Fuera del dataset publicado**, candidatos a
      una entrega posterior; copia local en `builder4c/out_v9_cand/`. En
      yaml-cpp 2, 3 y 4 se regeneró la parte 3: una reejecución de kills hecha
      a la vez que la generación había hecho fallar la compilación en todas
      las tandas y se descartaron mutantes válidos (nunca hacer las dos cosas
      a la vez). Los 1.379 mutantes solo-`TIME` se repitieron con 60 s, hasta
      4 tests por mutante y 1–3 ejecuciones: ninguno de los 4.557 pares pasa,
      así que no cambia ningún `Status` ni hay pares inestables. Trampa: con
      `ulimit -f` los tests que escriben sin fin salen FAIL/EXC en vez de
      TIME (no copiar esos tipos al raw) y `ctest` deja un
      `LastTest.log.tmp*` de 300 MB por corte; hay que borrarlos sobre la
      marcha.
- [x] **Seshat (PMT-NLC) cross-version sobre el dataset v8 (2026-12-23)**, los
      8 proyectos, ~10,7 h de entrenamiento en la GPU del servidor (compartida).
      Entrenamiento con todas las versiones menos las dos últimas, validación
      con la penúltima, prueba con la última; parada tras 3 épocas sin mejorar.
      F1 killed (todos los pares → solo los que no están en entrenamiento):
      fmt 0,716 → 0,709; aws-c-common 0,946 → 0,860; SPIRV-Tools 0,833 → 0,678;
      libevent 0,874 → 0,759; nng 0,909 → 0,815; Catch2 0,846 → 0,664; libyang
      0,928 → 0,917; cppcheck 0,676 → 0,483 (media 0,841 → 0,736). Entre el 64
      y el 94 % de los pares de prueba son idénticos a uno de entrenamiento
      para lo que ve el modelo (fmt 9 %): dar siempre las dos cifras. La AUC
      oficial usa predicciones binarias. Trampas del código `soda-multilang`:
      `run.sh` fija `GPUID="2"` (entrena en CPU sin avisar si no existe) y la
      GPU exige un PyTorch más nuevo que el recomendado. Scripts y resultados
      en `builder4c/out_v8_seshat/` (fuera de git). Falta cross-project (los 8
      pliegues están en `macros_c.py`, sin ejecutar).

## Resultados de la demo (Demo_1)

Ejecutado en WSL Debian (g++ 14, gcov 14). Salidas en `builder4c/demo/out/Demo_1/`:

- **94 mutantes válidos** generados (0 descartados por no compilar),
  **83 cubiertos**, **70 muertos**, **13 vivos** (los 11 mutantes de `sign()`
  quedan sin cubrir a propósito: ninguna prueba la ejercita).
- Kills de los tres tipos, como en Major: `FAIL` (asserts), `EXC`
  (excepción sin capturar / SIGFPE en `safe_div` y `gcd`), `TIME`
  (bucle infinito al mutar `i <= to` → `true` en `sum_range`).
- `Demo_1_results.csv`: 83 filas × 19 columnas (esquema idéntico al Java);
  operadores: ROR 30, AOR 28, LVR 12, COR 8, STD 5.
  Supervivientes realistas, p. ej. `n % 2 == 0 → n % 2 <= 0` en `is_even`
  (solo se detecta con impares negativos, no testeados).
- `Demo_1_test_map.csv`: 11/11 tests con su código fuente extraído.

## Notas de entorno

- WSL: Ubuntu (por defecto) no tiene `cmake` ni librerías de desarrollo y
  `sudo` pide contraseña; Debian (parada) tiene `g++`, `make`, `gcov`,
  `python3` sin `cmake`/`ninja`. Para el batch usar Docker (imagen
  `pmt-batch`; el volumen `pmt_work` se borró el 2026-09-13 y se recrea
  solo al relanzar `run_batch.sh`, que vuelve a clonar y compilar).
- Limpieza 2026-09-13: eliminados `defects4c/`, `builder4c/out_batch/`,
  `out_run2_*`, `demo/out/`, logs y cachés; se conserva
  `builder4c/out_batch_docker/` como fuente de `dataset/`.
- El dev container (`.devcontainer/`) usa clang-20 (entorno de la fase
  previa; para el batch basta `builder4c/docker/`).
- Nunca hacer `git push` (regla del proyecto). Commits solo locales.
