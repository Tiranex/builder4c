#!/usr/bin/env bash
# Procesa en Linux nativo (sin Docker) varias versiones de un proyecto, una
# detras de otra, gastando el minimo disco: por cada version
#   1. pmt.batch_projects --version V  (clone, build, cobertura, mutacion, CSV)
#   2. pmt.verify_dataset (estatica + --replay $REPLAY KILLED y SURVIVED)
#   3. source_snapshot/ (fuentes mutados y tests enlazados en el commit)
#   4. borra $WORK/<proyecto>@V (checkout + builds) si la verificacion da OK
#
#   ./native/run_versions.sh <proyecto> <out> [id ...]   # sin ids: todas
#   ./native/run_versions.sh CESNET___libyang out_ver_ly
#   EXTRA="--smoke" REPLAY=2 ./native/run_versions.sh catchorg___Catch2 out_smoke 1
#
# Variables: PMT_HOME (~/pmt; deps de build_deps.sh), WORK ($PMT_HOME/work),
# REPLAY (20), KEEP_WORK=1 (no borrar), EXTRA (args extra del batch).
# El resumen queda en <out>/versions.log.
set -uo pipefail
cd "$(dirname "$0")/.."                       # builder4c/
source <(./native/env.sh)
PROJECT="$1"; OUT="$2"; shift 2
WORK="${WORK:-$PMT_HOME/work}"
REPLAY="${REPLAY:-20}"
mkdir -p "$OUT" "$WORK"
LOG="$OUT/versions.log"
log() { echo "[$(date '+%F %T')] $*" | tee -a "$LOG"; }

versions=("$@")
if [ ${#versions[@]} -eq 0 ]; then
    mapfile -t versions < <(python3 -c "
from pathlib import Path
from pmt.batch_projects import load_versions
for v in load_versions(Path('projects_v1') / '$PROJECT'):
    print(v['id'])")
fi
short="${PROJECT##*___}"
log "inicio $PROJECT: versiones ${versions[*]}"

for v in "${versions[@]}"; do
    pdir="$OUT/${short}_$v"
    wdir="$WORK/$PROJECT@$v"
    log "$PROJECT@$v: batch"
    # shellcheck disable=SC2086
    python3 -m pmt.batch_projects --projects projects_v1 --work "$WORK" --out "$OUT" \
        --only "$PROJECT" --version "$v" ${EXTRA:-} >> "$OUT/batch.log" 2>&1
    if [ ! -f "$pdir/${short}_${v}_results.csv" ]; then
        log "$PROJECT@$v: FALLO en el batch (ver $OUT/progress.log); se conserva $wdir"
        continue
    fi
    log "$PROJECT@$v: verificacion (replay $REPLAY)"
    if python3 -m pmt.verify_dataset --projects projects_v1 --replay "$REPLAY" \
            --project-dir "$pdir" --repo "$wdir/repo" \
            --json-out "$pdir/verification.json" > "$pdir/verification.log" 2>&1; then
        verified=1
        log "$PROJECT@$v: verificacion OK"
    else
        verified=0
        log "$PROJECT@$v: verificacion CON ERRORES (ver $pdir/verification.log); se conserva $wdir"
    fi
    n=$(python3 -c "
from pathlib import Path
from pmt.publish_dataset import snapshot
print(snapshot(Path('$pdir'), Path('$wdir/repo')))")
    log "$PROJECT@$v: $n ficheros en source_snapshot/"
    if [ "$verified" = 1 ] && [ "${KEEP_WORK:-0}" != 1 ]; then
        rm -rf "$wdir"
        log "$PROJECT@$v: borrado $wdir"
    fi
done
log "fin $PROJECT"
