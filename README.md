# Dataset PMT para C++ (Predictive Mutation Testing)

Este repositorio contiene:

- **`dataset_versions/`** (generado, excluido de git) — el dataset de
  mutantes de 39 versiones de ocho proyectos C/C++ reales (libyang,
  aws-c-common, Catch2, cppcheck, fmt, SPIRV-Tools, libevent y nng;
  230.408 mutantes;
  escenarios cross-project y cross-version), documentado en
  [`DATASET.md`](DATASET.md), con exactamente el mismo esquema (19 columnas) que los datasets PMT generados en
  Java con la herramienta [Major](https://mutation-testing.org/), más su
  `test_map` y un reporte por versión.
- **`builder4c/pmt/`** — el pipeline que lo genera (Python 3, solo librería
  estándar): un "Major para C++" que genera mutantes (ROR, AOR, COR, LVR, STD, LOR,
  SOR, ORU),
  los compila, mide cobertura real por test con gcov, ejecuta solo los tests
  que cubren la línea mutada y emite los ficheros raw de Major
  (`mutants.log`, `testMap.csv`, `covMap.csv`, `killMap.csv`, ...), de los que
  se construye el dataset. Ver [`builder4c/pmt/README.md`](builder4c/pmt/README.md).
- **`builder4c/projects_v1/`** — la definición de los proyectos C++
  (repositorio, commit, flags de CMake) y los ajustes por proyecto
  (`pmt_overrides.json`).
- **`builder4c/docker/`** — imagen y script para reproducir el batch completo
  en un contenedor desatendido. Guía detallada en
  [`builder4c/GUIA_UBUNTU.md`](builder4c/GUIA_UBUNTU.md).
- **`builder4c/demo/`** — proyecto C++ mínimo (lib + tests) para probar el
  pipeline de principio a fin en unos minutos.

## Reproducir el dataset

El dataset de versiones (`dataset_versions/`, 39 versiones de ocho
proyectos) se genera en un Linux sin Docker ni permisos de
administrador con los scripts de `builder4c/native/`, y se documenta en
[`DATASET.md`](DATASET.md). Requisitos: Ubuntu 24.04 o 26.04 (el dataset actual, con GCC 15.2) con `build-essential
cmake ninja-build git python3 pkg-config libssl-dev zlib1g-dev`; las
dependencias que faltan (cmocka, pcre2 y los shims) las compila
`build_deps.sh` en `~/pmt/deps`. Sin dependencias Python.

```bash
cd builder4c
python3 -m unittest discover -s tests_pmt          # tests del pipeline
./native/build_deps.sh                              # una vez por maquina

# 1) humo: el pipeline completo con 5 mutantes en una version de cada proyecto
EXTRA="--smoke" REPLAY=2 ./native/run_versions.sh CESNET___libyang out_smoke 8

# 2) las 39 versiones de projects_v1/<p>/versions.json en tandas paralelas
#    (una linea por tanda: nombre, proyecto, versiones; cada tanda procesa sus
#    versiones una detras de otra: batch -> verify_dataset --replay 20 ->
#    source_snapshot/ -> borra el checkout y los builds). Espera a que la
#    maquina este poco cargada. Las versiones grandes, en su propia tanda.
STREAMS="ly_a CESNET___libyang 8 10
ly_b CESNET___libyang 13 15
aws_a awslabs___aws-c-common 1 2 3
aws_b awslabs___aws-c-common 4 5
catch_a catchorg___Catch2 1 2
catch_b catchorg___Catch2 3 4
catch_c catchorg___Catch2 5
cpc16 danmar___cppcheck 16
cpc20 danmar___cppcheck 20
cpc24 danmar___cppcheck 24
cpc28 danmar___cppcheck 28
cpc31 danmar___cppcheck 31
fmt fmtlib___fmt 4 7 10 13 14
spv1 KhronosGroup___SPIRV-Tools 1
spv3 KhronosGroup___SPIRV-Tools 3
spv6 KhronosGroup___SPIRV-Tools 6
spv8 KhronosGroup___SPIRV-Tools 8
spv11 KhronosGroup___SPIRV-Tools 11
le1 libevent___libevent 1
le2 libevent___libevent 2
le3 libevent___libevent 3
le4 libevent___libevent 4
le5 libevent___libevent 5
nng1 nanomsg___nng 1
nng2 nanomsg___nng 2
nng3 nanomsg___nng 3
nng4 nanomsg___nng 4
nng5 nanomsg___nng 5" MAX_LOAD=25 PMT_BUILD_JOBS=4 ./native/launch_when_idle.sh

# 3) publicar: CSV concatenados, reporte y una carpeta por version
python3 -m pmt.publish_dataset --dest ../dataset_versions \
    --run out_ver_ly_a --run out_ver_ly_b --run out_ver_aws_a ...   # una por tanda
```

Si el extractor o el enlace de tests mejoran después de generar una
versión, `pmt.fix_raw` corrige su raw sin repetir la mutación (métodos de
`mutants.log` y tests repetidos) y `pmt.test_source_map --relink` vuelve a
enlazar sus tests; después se regenera el CSV con `pmt.build_dataset` y se
verifica con `pmt.verify_dataset` (ver `builder4c/pmt/README.md`).
`pmt.rejudge` busca tests inestables (cada test, cientos de veces sin
mutar) y reejecuta los kills con un límite amplio, y `pmt.apply_rejudge`
aplica el resultado al raw; así se corrigieron aws-c-common, libevent y nng
(`DATASET.md` §4, punto 9).

Límites efectivos (`projects_v1/<p>/pmt_overrides.json`): todos los
mutantes candidatos en líneas cubiertas, sin muestreo (`max_mutants: 0`);
600 s por mutante para ejecutar todos sus tests (`mutant_budget_s`); tope de
la fase de mutación de cada versión (`mutation_deadline_s`) de 12 h en
aws-c-common y Catch2, 24 h en libyang y fmt, 48 h en SPIRV-Tools, 72 h
en cppcheck y 96 h en libevent y nng (si se alcanza, la versión queda marcada como parcial y la
verificación falla); 4 h para medir la cobertura; timeout por test
`max(3 s, 10 × t + 2 s)` con `t` lo que tarda sin mutar (máximo 60 s, 120 s
en cppcheck y SPIRV-Tools); 4 tests en paralelo por mutante (12 en
libevent y nng). Los tests con puertos fijos (nng, `port_isolation`) se
ejecutan cada uno en su franja de puertos (`pmt/port_slots.py`) para que
las tandas paralelas no choquen, y en libevent y nng cada test se ejecuta
en su propio espacio de red y con su propio `/tmp` (`net_isolation`, con
`bubblewrap`); los tests
que fallan sin mutar en al menos el 1 % de 300 ejecuciones se quitan
(`unstable_tests`). En un servidor de 64 hilos, las 29
versiones de los seis primeros proyectos tardaron ~38 h de reloj en 23
tandas; libevent y nng, ~40 h y ~24 h en 5 tandas cada uno, más una
ejecución aparte de los operadores LOR, SOR y ORU (`--operators`) cuyos
mutantes se añaden al raw con `pmt.append_raw` (667 h de cómputo en total;
detalle en `dataset_versions/report.md` y en `DATASET.md`).

También se puede usar Docker (`builder4c/docker/run_batch.sh --only <p>
--all-versions`, ver [`builder4c/GUIA_UBUNTU.md`](builder4c/GUIA_UBUNTU.md)
§9–§11) y procesar otros proyectos de `projects_v1/` con
`--project-budget`/`--max-mutants`.

Demo end-to-end en un par de minutos (cualquier Linux con g++ y gcov):

```bash
python3 -m pmt.mutation_runner --config demo/demo___mathlib/mutation.json --out demo/out/Demo_1/raw
python3 -m pmt.build_dataset --input demo/out/Demo_1/raw --project Demo --version 1 \
    --language cpp --src-root demo/demo___mathlib --out demo/out/Demo_1
```

## Validación del formato

El generador se verificó contra un dataset Java real producido con Major:
todas las columnas derivables coinciden al 100 % en sus 194 filas
(`python3 -m pmt.validate_reference`). Los datos de esa referencia no se
redistribuyen en este repositorio; las reglas del formato que se dedujeron
están documentadas en [`CLAUDE.md`](CLAUDE.md) y en `builder4c/pmt/README.md`.

## Estructura

```
dataset_versions/           dataset publicado (CSV por versión + concatenados) + reporte
DATASET.md                  cómo se generó el dataset y en qué difiere del de Java
builder4c/pmt/              pipeline (mutación, cobertura, dataset, batch, validación)
builder4c/projects_v1/      proyectos C++ objetivo (project.json, pmt_overrides.json)
builder4c/native/           ejecucion en un Linux sin Docker ni sudo (build_deps, run_versions, launch_when_idle)
builder4c/docker/           Dockerfile + run_batch.sh
builder4c/demo/             proyecto de demostración
builder4c/GUIA_UBUNTU.md    guía de ejecución (dependencias, presupuestos, limitaciones)
```

El dataset generado (`dataset_versions/`), las salidas de ejecución (`builder4c/out_*`,
`builder4c/demo/out/`) y los datos de referencia Java (`Csv_1_*`) están
excluidos por `.gitignore`; el dataset se reproduce con los pasos anteriores.
