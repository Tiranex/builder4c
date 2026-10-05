#!/usr/bin/env bash
# Espera a que la maquina este poco cargada y lanza varias tandas de
# native/run_versions.sh en paralelo (una por linea de STREAMS). Pensado para
# servidores compartidos: no toca procesos ajenos y corre con nice.
#
#   MAX_LOAD=25 IDLE_CHECKS=5 ./native/launch_when_idle.sh
#
# MAX_LOAD: load average de 5 min por debajo del cual se lanza (25).
# IDLE_CHECKS: comprobaciones seguidas (cada 60 s) por debajo del umbral (5).
# Cada tanda escribe en out_ver_<nombre>/ (versions.log, progress.log...).
set -uo pipefail
cd "$(dirname "$0")/.."                       # builder4c/
MAX_LOAD="${MAX_LOAD:-25}"
IDLE_CHECKS="${IDLE_CHECKS:-5}"
export PMT_BUILD_JOBS="${PMT_BUILD_JOBS:-8}"
STREAMS="${STREAMS:-ly_a CESNET___libyang 8 10
ly_b CESNET___libyang 13 15
aws_a awslabs___aws-c-common 1 2 3
aws_b awslabs___aws-c-common 4 5
catch_a catchorg___Catch2 1 2
catch_b catchorg___Catch2 3 4
catch_c catchorg___Catch2 5}"
LOG="launch_when_idle.log"
log() { echo "[$(date '+%F %T')] $*" | tee -a "$LOG"; }

ok=0
log "esperando load5 < $MAX_LOAD durante $IDLE_CHECKS min"
while [ "$ok" -lt "$IDLE_CHECKS" ]; do
    load5=$(cut -d' ' -f2 /proc/loadavg)
    if awk -v l="$load5" -v m="$MAX_LOAD" 'BEGIN{exit !(l < m)}'; then
        ok=$((ok + 1))
    else
        ok=0
    fi
    [ "$ok" -lt "$IDLE_CHECKS" ] && sleep 60
done
log "load5=$(cut -d' ' -f2 /proc/loadavg): lanzando"
while read -r name project ids; do
    [ -n "$name" ] || continue
    # shellcheck disable=SC2086
    nohup nice -n 10 ./native/run_versions.sh "$project" "out_ver_$name" $ids \
        > "out_ver_$name.log" 2>&1 &
    log "tanda $name: $project versiones $ids (pid $!)"
done <<< "$STREAMS"
wait
log "todas las tandas terminadas"
