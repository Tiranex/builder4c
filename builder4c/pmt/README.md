# pmt — Predictive Mutation Testing dataset para C++

Replica en C++ el pipeline de datasets PMT usado con proyectos Java
(herramienta **Major**), produciendo exactamente el mismo esquema de salida
que el dataset de referencia `Csv_1_results`.

## Flujo completo

```
proyecto C++ (CMake/Make + tests)
        │
        ▼
pmt.mutation_runner        (equivale a ejecutar Major)
        │  genera y ejecuta mutantes: compila cada mutante, corre solo los
        │  tests que cubren la linea mutada (cobertura real via gcov)
        ▼
raw estilo Major:  mutants.log · testMap.csv · covMap.csv · killMap.csv
                   kill.csv · summary.csv
        │
        ▼
pmt.build_dataset          (procesado intermedio + extraccion de fuentes)
        │
        ▼
[Proyecto]_[version]_results.csv    (una fila por mutante, 19 columnas)
[Proyecto]_[version]_test_map.csv   (TestMethod, TestMethodCode)
```

## Uso rapido (demo incluida)

Desde `builder4c/` en Linux (dev container, WSL o el contenedor de `../docker/`):

```bash
# 1. mutacion completa del proyecto demo (build, cobertura, mutantes)
python3 -m pmt.mutation_runner \
    --config demo/demo___mathlib/mutation.json \
    --out demo/out/Demo_1/raw

# 2. dataset final con el esquema del dataset Java
python3 -m pmt.build_dataset \
    --input demo/out/Demo_1/raw \
    --project Demo --version 1 --language cpp \
    --src-root demo/demo___mathlib \
    --out demo/out/Demo_1

# 3. (opcional) validar el pipeline contra el dataset Java de referencia
python3 -m pmt.validate_reference \
    --raw ../Csv_1_fixed_mutations/Csv_1_fixed \
    --ref-results ../Csv_1_results/Csv_1_results.csv \
    --ref-test-map ../Csv_1_results/Csv_1_test_map.csv
```

`build_dataset` tambien procesa directamente el raw Java de Major
(`--language java`), por lo que sirve para regenerar datasets de ambos
ecosistemas con un unico codigo.

## Equivalencias Java ⇄ C++

| Concepto Java (Major)            | Equivalente C++ (pmt)                        |
|----------------------------------|----------------------------------------------|
| clase `org.paquete.Clase`        | ruta del fichero: `src.calculator`           |
| test `Clase[metodo]`             | `tests.test_calculator[test_x]`              |
| cobertura instrumentada de Major | gcov (`--coverage`) por test                 |
| kill `FAIL`                      | test sale con codigo != 0 (assert)           |
| kill `EXC`                       | proceso muere por senal (abort/segv/sigfpe)  |
| kill `TIME`                      | timeout del runner                           |
| mutante no tipable (no generado) | mutante que no compila (descartado)          |

## Divergencias conocidas respecto al dataset de referencia

Verificado con `validate_reference` sobre las 194 filas de `Csv_1_results`:
todas las columnas derivables coinciden al 100 %. Diferencias documentadas:

- **Orden interno de `PassingTests`/`Tests`**: la referencia conserva el orden
  de ejecucion por mutante interno de Major (no derivable de los ficheros en
  bruto; hay ciclos entre filas). `pmt` ordena por `TestNo`. Los conjuntos son
  identicos; `Tests = KillingTests + PassingTests` se cumple en ambos.
- **Filas descartadas**: la referencia solo contiene mutantes cuyo metodo pudo
  extraer su herramienta de fuentes Java (194 de 612 cubiertos); `pmt` aplica
  la misma regla (descarta si la extraccion falla) pero su extractor no
  reproduce los fallos/truncamientos del extractor original.
- **Descriptores de tipo**: Major anota tipos (`==(int,int)`); en C++ textual
  no hay resolucion de tipos y se emite el operador sin tipos (`==`). Estos
  campos no forman parte del dataset final.

## Modulos

- `major_format.py` — E/S de los ficheros en bruto (formato Major exacto)
- `source_extract.py` — extraccion de metodos/funciones + tokenizador PMT
- `dataset.py` / `build_dataset.py` — dataset final (19 columnas + test_map)
- `cpp_mutator.py` — operadores ROR/AOR/COR/LVR/STD/LOR/SOR/ORU sobre C++ textual,
  con las variantes de Major: ROR (3 por operador; contra `NULL`/`nullptr`
  solo `== → FALSE` y `!= → TRUE`, como Major con referencias), AOR, COR (`&&`/`||` →
  `==`/`!=`, LHS, RHS, TRUE/FALSE, y condicion simple de `if`/`while` →
  TRUE/FALSE), LVR (`true`↔`false`, `0`→POS/NEG, POS→`0`/NEG, NEG→`0`/POS)
  , STD (`<CALL>`, `<ASSIGN>`, `<INC>`, `<DEC>` → `<NO-OP>`), LOR (`&`, `|`,
  `^` → los otros dos; no el `&` de direccion ni de referencia), SOR (`<<` ↔
  `>>`) y ORU (`-x`, `~x`, `+x` → los otros dos; no sobre literales). Con
  `--operators LOR,SOR,ORU` el runner genera solo esos operadores, y
  `append_raw.py` fusiona ese raw con uno ya publicado de la misma version
  (tests por nombre, mutantes numerados a continuacion). `Method` es
  `nombre(tipos)` con los tipos normalizados (`const struct x*`,
  `unsigned char`) y, en C++, la clase del metodo (`TrackerBase::isComplete()`)
- `coverage_gcov.py` — matriz test↔linea con gcov (`collect_coverage`: binario
  propio + `.gcov` de texto, demo; `collect_coverage_json`: proyectos
  CMake/ctest via `gcov --json-format`, incluye cabeceras; se activa con
  `"coverage": {"mode": "gcov_json", ...}` en `mutation.json`)
- `mutation_runner.py` — orquestador de la mutacion C++ (con cobertura:
  solo tests que cubren las fuentes, solo mutantes en lineas cubiertas;
  `--max-mutants N` muestrea uniformemente N candidatos, `0` los procesa
  todos, que es lo que usan los proyectos con `versions.json`)
- `merge_shards.py` — une las `k` partes de una version generada con
  `--shard i/k` (cada parte, 1 de cada `k` candidatos, con su propio `--work`
  y `--out`): renumera mutantes, empareja tests por nombre y suma los
  contadores de `meta.json` (`shards`). Quita de todas las partes los tests de
  `unstable_tests` (`tests_quitados_al_fusionar`)
- `batch_projects.py` — batch sobre `projects_v1` (CMake/ctest + build
  instrumentado para cobertura; `--only`, `--project-budget`,
  `--max-mutants`, `--version`/`--all-versions`); ver `../GUIA_UBUNTU.md`
  y `../docker/`
- `merge_datasets.py` — concatena los `<Proyecto>_<v>_results.csv` /
  `_test_map.csv` / `_test_sources.csv` del batch en `pmt_dataset_results.csv`
  / `pmt_dataset_test_map.csv` / `pmt_dataset_test_sources.csv`, anteponiendo
  las columnas `Project,Version`, y reune los `_meta.json` (commit por
  version) en `pmt_dataset_meta.json`
- `test_source_map.py` — enlace test de ctest → codigo del caso de prueba
  (ver siguiente seccion)
- `test_naming.py` — nombre de cada test en el dataset (`<fichero>.<caso>`)
- `validate_reference.py` — verificacion contra el dataset Java publicado
- `verify_dataset.py` — verificacion estatica y por reejecucion de un
  dataset generado (ver seccion propia)
- `publish_dataset.py` — monta el `dataset/` publicable a partir de las
  salidas del batch
- `fix_raw.py` — corrige un raw ya generado sin repetir la mutacion:
  recalcula el metodo de cada mutante de `mutants.log` con el extractor
  actual y fusiona los tests de nombre repetido (renumerando los `TestNo`);
  anota cada correccion en `meta.json` (`post_fixes`). Despues se regenera
  el CSV con `build_dataset` y se verifica con `verify_dataset`
- `rejudge.py` / `apply_rejudge.py` — fiabilidad de las etiquetas: tests que
  fallan sin mutar y kills que no se repiten (ver *Fiabilidad de los kills*)

Sin dependencias fuera de la libreria estandar de Python 3.8+.
Tests unitarios: `python3 -m unittest discover -s tests_pmt` (desde `builder4c/`).

## Enlace test ctest → codigo del caso de prueba

En los proyectos reales el "test" es cada entrada de `ctest -N` (o cada
caso, ver *Expansion*). En el `testMap.csv` raw se guarda el nombre con el
que se ejecuta (`ctest.<Proyecto>[<test ctest>]`); en el dataset
(`TestMethod`, `Tests`...) el nombre es `<fichero del test>.<caso>`, como
`paquete.ClaseTest.metodo` en Java (`tests.hash_table_test.test_hash_table_eq`,
`tests.utests.schema.test_schema_stmts.test_identity`): la "clase" es la ruta
del fichero que define el test, la parte de metodo no lleva puntos (`.` →
`_`) y los duplicados se numeran (`pmt/test_naming.py`); sin fichero
enlazado se mantiene `ctest.<Proyecto>`. `test_source_map.py`
resuelve donde vive su codigo combinando `ctest --show-only=json-v1`
(comando y argumentos de cada test) con un indice de los ficheros de test
del repo:

| Estrategia | Cuando | Granularidad |
|---|---|---|
| `aws_test_case` | `driver <nombre>` y `AWS_TEST_CASE(<nombre>, fn)` | funcion `fn` |
| `catch_test_case` | un argumento coincide con `TEST_CASE("...")` / `SCENARIO` / `TEMPLATE_TEST_CASE` | ese bloque |
| `test_macro` | macro propia con cuerpo `XXX_TEST_CASE(nombre) {` | ese bloque |
| `gtest_filter` | `--gtest_filter=Suite.Name` o nombre `Suite.Name` | `TEST(Suite, Name)` |
| `subtest` | id expandido `<test>/<funcion>` (ver abajo) | esa funcion |
| `subtest_other_file` | la funcion registrada (`UTEST(fn)` en el `main()`) se define en otro `.c` del mismo binario | esa funcion |
| `subtest_unresolved` | registrada pero sin definicion localizable | sin codigo (`none`), nunca el `main()` |
| `registered_function` | Catch2 `REGISTER_TEST_CASE(fn, "nombre")` | funcion `fn` |
| `script` | comando python/bash con un fichero del repo | fichero |
| `aws_test_macro` | test generado por una macro con `##` (`DEFINE_*_TEST(fn, ...)`) | invocacion + `#define` expandido + funciones argumento (`macro`) |
| `exe_stem` | ejecutable `utest_x` / `x_test` (o un argumento: `regress_fuzz_<x>`) ↔ fichero de test | fichero |
| `ctest_definition` | test sin caso concreto (Catch2 `--list-tests`, `-h`...) | `add_test(...)` + `set_tests_properties(...)` del CMakeLists (`ctest`) |
| `none` | sin correspondencia | — |

Salidas: `raw/test_sources.csv` (TestNo, fichero, linea, funcion, granularidad,
estrategia, comando), `raw/ctest_tests.json` (json-v1 crudo) y
`raw/meta.json` (repo, **commit**, fuentes mutadas, limites). `build_dataset`
usa `test_sources.csv` para rellenar `TestMethodCode` (misma convencion que
el dataset Java: lineas sin indentacion, desde la linea del nombre, sin la
llave final) y escribe `<P>_<v>_test_sources.csv` con una columna
`SourceUrl` = enlace permanente `repo/blob/<commit>/<fichero>#L<linea>`.

**Expansion en sub-tests** (`test_expansion` en `mutation.json` /
`pmt_overrides.json`): cuando un test de ctest es un binario con muchos
casos, cada caso pasa a ser un test (`<test>/<caso>` en el testMap raw)
con enlace a su funcion:

| Modo | Listado de casos | Ejecucion de un caso |
|---|---|---|
| `cmocka` | funciones `UTEST()` / `cmocka_unit_test*()` del fichero del binario | `LD_PRELOAD=libcmocka_filter.so CMOCKA_TEST_FILTER=<fn> ctest -R ^<test>$` |
| `gtest` | `<exe> --gtest_list_tests` (un nombre repetido, p. ej. dos `TEST_F` iguales en espacios de nombres anonimos de ficheros distintos, es un solo test: el filtro los ejecuta juntos) | `GTEST_FILTER=Suite.Name ctest -R ^<test>$` |
| `catch2` | `<exe> --list-tests --verbosity high -r xml` (trae fichero y linea) | `cd <wd> && exec timeout -k 5 T <exe> "<nombre escapado>"` (sin ctest) |
| `cppcheck` | `TEST_CASE(x)` de cada fixture `TestFixture("TestX")` en `test/*.cpp` (un test ctest por fixture con `-DREGISTER_TESTS=ON`) | `testrunner TestX::x` |
| `nuts` | `<exe> --list` de los binarios NUTS/acutest cuyo fichero tiene una tabla `{ "nombre", fn }` (nng); enlace a `fn` | `cd <wd> && exec timeout -k 5 T <exe> "<nombre>"` (sin ctest) |
| `tinytest` | `regress --list-tests` (`grupo/caso`); enlace leyendo las tablas `testcase_t` tras `gcc -E -P` con los flags de `compile_commands.json` (en los casos *legacy*, la funcion es el quinto campo) | `cd <wd> && exec env <ENVIRONMENT del test ctest> timeout -k 5 T regress grupo/caso` |

- La cmocka 1.1.7 de Ubuntu **no** lee ninguna variable de filtro: la imagen
  Docker compila `docker/cmocka_filter.c`, un shim `LD_PRELOAD` que llama a
  `cmocka_set_test_filter()` con `$CMOCKA_TEST_FILTER` (ruta configurable con
  `PMT_CMOCKA_PRELOAD`).
- En `catch2` el binario se llama directamente (ctest no puede pasarle el
  filtro); el timeout de coreutils devuelve 124 (`TIME`) y la muerte por
  senal ≥ 128 (`EXC`). En la fase de cobertura se usa el binario de
  `build-cov`.
- `expand_tests` (regex) limita que tests de ctest se expanden (Catch2:
  `^RunTests$`, la suite completa); `exclude_tests` (regex) descarta tests
  de ctest antes de todo.
- Granularidad `section`: cuando un `add_test` de Catch2 lanza
  `SelfTest "<caso>" -c <seccion> [-c <sub>]`, `TestMethodCode` contiene el
  `TEST_CASE` sin las `SECTION` hermanas que no se ejecutan (columna
  `Sections` de `test_sources.csv`).

Ejecucion de los tests de cada mutante (`mutation.json`): `test_workers`
en paralelo; cada test que falla en paralelo se reejecuta solo y ese es su
veredicto (interferencias entre tests, p. ej. `utest_inout/test_output_fd`
de libyang, no generan kills falsos). Limite por test =
`min(timeout_s, max(timeout_floor_s, timeout_factor × t_base + 2))` con
`t_base` medido en la linea base (`raw/test_timeouts.csv`); si mas de 3
tests agotan el tiempo, se confirman 3 a solas y, si repiten, se aceptan
todos (bucle infinito sistematico).

`port_isolation` (`pmt_overrides.json`, nng): para tests que usan puertos
TCP fijos (`-p TEST_PORT=13000`, un unico argumento numerico) o un fichero
contador de puertos por build (`NUTS_PORT_FILE`), cada ejecucion reserva
una franja libre con `pmt/port_slots.py` (un `flock` por franja en
`/tmp/pmt_port_slots`, que el sistema libera aunque el proceso muera) y
recibe `PMT_PORT` y su propio `NUTS_PORT_FILE`; los tests enteros se llaman
con su comando registrado en ctest y el puerto sustituido. Asi las tandas y
los tests en paralelo no chocan por el mismo puerto. `verify_dataset`
construye los mismos comandos.

`net_isolation` (libevent y nng) va un paso mas alla: cada ejecucion de test
tiene su propio espacio de red (`bwrap --unshare-net`, solo con `lo`) y su
propio `/tmp` vacio (`--tmpfs /tmp`), salvo los tests de `host_network_tests`
(regex), que necesitan la red de la maquina. El `/tmp` propio separa los
sockets Unix con ruta, que el espacio de red no separa (nng: `nng.ipc`
escucha en `/tmp/nng_ipc_test_<puerto>`). Los puertos de los tests de nng (38000-40000) caen en el rango
efimero de Linux, asi que, aun con franjas, podian chocar con conexiones
salientes o sockets en TIME-WAIT de otros procesos. Necesita `bubblewrap`; si no
funciona (contenedores sin permiso para crear espacios de red), el batch lo
avisa y sigue sin aislamiento.
`unstable_tests` (`{id del test: motivo}`) quita tests por nombre, tambien
sub-tests (`exclude_tests` solo mira nombres de ctest). En tinytest
(libevent) la alarma propia de la suite, 30 s por caso, se alarga siempre
por encima del limite del test (`--timeout`).

Para abaratar cada mutante: `build_targets` limita ninja a los binarios de
test que se usan (los demas tests se quitan con `exclude_tests`), util cuando
una biblioteca basica la enlaza toda la suite (abseil-cpp: 27 de ~240), y
`gtest_direct` ejecuta los casos gtest llamando al binario registrado en ctest
con `GTEST_FILTER`, en su directorio y con su entorno, sin pasar por ctest.
`verify_dataset` sigue reejecutando con ctest, asi que comprueba tambien que
las dos vias dan el mismo veredicto.

`pmt.test_source_map --relink [--expansion catch2 --expand-only ^RunTests$]`
vuelve a enlazar un raw ya generado con el indice actual sin empeorar
nunca un enlace previo; despues `pmt.build_dataset` regenera los CSV.
`pmt.publish_dataset` monta `dataset/` (copia de proyectos, `source_snapshot/`
con los fuentes mutados y los ficheros de test en el commit, CSV
concatenados y reporte).

El runner guarda ademas `raw/mutant_locations.csv` (posicion exacta de cada
mutante: `mutants.log`, como en Major, solo guarda la linea; `StartOff` y
`EndOff` son offsets de **caracteres** del fichero leido como UTF-8, no de
bytes) y procesa los mutantes en orden aleatorio determinista cuando hay
deadline, para que un corte por tiempo no deje fuera los ultimos ficheros.
`raw/meta.json` anade `candidates`, `discarded_no_compile`,
`discarded_budget` (mutantes cuya matriz no se completo en
`mutant_budget_s`), `partial`/`partial_reason` (el deadline corto la fase de
mutacion; `verify_dataset` lo da como error) y `tool_commit` (commit de
builder4c: `PMT_TOOL_COMMIT`, fichero `TOOL_COMMIT` o `git rev-parse`).

`mutants.log` conserva los `::` de C++ en la localizacion
(`src.x@Clase::metodo(std::string)`): el lector la delimita hasta el primer
`:<linea>:`. Los campos `from`/`to` nunca llevan `:`. En COR sobre una
condicion simple la etiqueta sigue la convencion del `mutants.log` de Major:
`to=TRUE` con `After=false` y `to=FALSE` con `After=true` (el codigo
ejecutado es siempre el de `After`).

## Fiabilidad de los kills

Un test que a veces falla sin mutar nada, o un limite de tiempo corto, dan
kills que no se repiten. Se comprueba despues de generar, sobre el checkout
compilado de la version y sin repetir la mutacion:

```bash
# 1. tests inestables: cada test, N veces sin mutar
python3 -m pmt.rejudge stability --raw <P>_<v>/raw --repo <work>/repo \
    --runs 200 --workers 12 --out estabilidad.json
# 2. reejecutar los kills con un limite amplio (--select only-time|any-time|all)
python3 -m pmt.rejudge time --raw <P>_<v>/raw --repo <work>/repo --select all \
    --skip-tests excluidos.txt --limit 60 --runs 3 --shard 0/3 --out r.0.jsonl
# 3. aplicar al raw (sin --write solo informa), regenerar los CSV y verificar
python3 -m pmt.apply_rejudge --raw <P>_<v>/raw --exclude excluidos.csv \
    --results r.*.jsonl --select all --limit 60 \
    [--confirm c.*.jsonl --confirm-limit 180] --write
```

- Cada par (test, mutante) se ejecuta una vez; si el test pasa, se repite
  hasta `--runs` y decide la mayoria. Cada mutante KILLED tiene que conservar
  al menos un test que falle en todas sus repeticiones (`--confirm one`).
- `--confirm` es otra pasada, con un limite mayor, de los mutantes que solo
  mueren por `TIME`: si el test acaba pasando, el kill se quita.
- `apply_rejudge` exige que esten todos los pares pedidos y que no quede
  ningun mutante por confirmar; `TestNo` y `MutantNo` no se renumeran.
- Si un par aparece en varios ficheros (un mutante repetido en otra pasada,
  p. ej. con `--mutants` y mas `--runs` para desempatar), cuentan todas sus
  ejecuciones juntas.
- `--replace f.jsonl ...`: los pares de esos ficheros se juzgan solo con sus
  ejecuciones y descartan las de `--results` (una pasada repetida porque la
  anterior se hizo en malas condiciones, p. ej. sin el `/tmp` propio).
- `--shard i/k` reparte los mutantes por `MutantNo % k`: las tandas no se
  solapan aunque cambie la lista de mutantes.
- Deja en el raw `rejudge.csv` (veredicto anterior, nuevo y ejecuciones de
  cada par), `nondeterministic.csv` (mutantes cuyo estado depende de la
  ejecucion) y el resumen en `meta.json` (`post_fixes`,
  `fiabilidad_de_kills`).

`pmt.unstable_pairs` deja fuera del dataset lo que depende del azar, sin tocar
la matriz del raw:

```bash
python3 -m pmt.unstable_pairs --raw <P>_<v>/raw \
    --runs verificacion=v.jsonl muestra=s.jsonl --write
```

- Escribe `unstable_pairs.csv`: los pares (test, mutante) con algun `PASS` y
  algun fallo entre sus ejecuciones, las de `rejudge.csv` y las de `--runs`
  (otras pasadas, con el formato de salida de `rejudge time`).
- Completa `nondeterministic.csv` con los mutantes sin resultado firme que
  descubran esas otras pasadas.
- `build_dataset` no genera fila para los mutantes de `nondeterministic.csv` y
  quita los pares de `unstable_pairs.csv` de `Tests`, `KillingTests` y
  `PassingTests`; se detiene si un mutante se queda sin resultado firme y no
  esta registrado. `verify_dataset` comprueba las dos cosas.

## Varias versiones por proyecto (cross-version)

`projects_v1/<p>/versions.json` lista los commits de un proyecto que forman
sus versiones:

```json
{"versions": [
  {"id": "8", "commit": "<sha de 40>", "date": "2021-05-25",
   "label": "Defects4C bug 8 (commit_after)", "source": "defects4c",
   "overrides": {"cmake_flags": ["-DENABLE_BUILD_TESTS=ON"]}}
]}
```

- `id`: version del dataset (`<P>_<id>_results.csv`, como `Csv_1` en
  Defects4J). En libyang es el numero de bug de Defects4C (orden por fecha);
  en aws-c-common y Catch2, que no tienen bugs suficientes en Defects4C, un
  numero correlativo por fecha sobre releases.
- `overrides`: claves de `pmt_overrides.json` que cambian solo en esa
  version (p. ej. libyang renombro `ENABLE_BUILD_TESTS` a `ENABLE_TESTS`).
- Se mutan los mismos `sources` en todas las versiones; los que aun no
  existen en un commit se omiten en esa version (queda en `progress.log`).

```bash
./docker/run_batch.sh --only CESNET___libyang --all-versions     # todas
./docker/run_batch.sh --only CESNET___libyang --version 8 --version 10
```

Cada version usa su propio directorio de trabajo (`<work>/<p>@<id>/repo`,
`build`, `build-cov`) y su salida va a `<out>/<P>_<id>/`; `meta.json` guarda
`version`, `version_label`, `version_date`, `version_source` y `work_dir`.
Sin `--version`/`--all-versions` se procesa el commit de `project.json`
como version 1. Al reutilizar un checkout que esta en otro commit, el batch
hace `fetch` + `checkout` del commit pedido (antes lo reutilizaba tal cual).

## Verificacion del dataset (`verify_dataset.py`)

```bash
python3 -m pmt.verify_dataset --projects projects_v1 --replay 25     --project-dir out_run3_aws/aws-c-common_1 --repo /pmt_work/awslabs___aws-c-common/repo
```

- **Estatica**: recalcula con codigo independiente todo lo derivable del raw
  y del fuente en el commit (Status/Label/Killing/Passing/Tests contra
  killMap/covMap, SrcMethodKey, MutSrcLineNo, Body, SrcLines, Before/After,
  BeforePMT/AfterPMT, tests existentes, test_sources con fichero/linea
  validos, commit = el de su version en `versions.json` o, sin version,
  `commit_hash` de `project.json`). Ademas son errores: una misma funcion
  (`Class`, `Method`) con varias `SrcMethodKey`, un `TestMethodCode` que es
  el `main()` que registra el test, un `Method` distinto del de
  `mutants.log`, una ejecucion parcial (`partial` en `meta.json`), un
  nombre de test repetido en `testMap.csv` y filas repetidas en
  `covMap.csv`/`killMap.csv`.
- **Dinamica** (`--replay N`, dentro del contenedor): reaplica N mutantes
  `KILLED` y N `SURVIVED` en sus offsets exactos, recompila y reejecuta sus
  tests: los `KILLED` deben volver a fallar y los `SURVIVED` pasar.

Uso manual sobre un build ya configurado:

```bash
python3 -m pmt.test_source_map --build-dir /pmt_work/X/build \
    --repo /pmt_work/X/repo --tests-from out/X_1/raw/testMap.csv --out out/X_1/raw
```
