/*
 * Shim LD_PRELOAD: marca el proceso como no volcable (sin core dump).
 *
 * En maquinas con core_pattern apuntando a un recolector (apport,
 * systemd-coredump), cada crash de un mutante tarda ~1 s extra mientras se
 * entrega el volcado, aunque `ulimit -c` sea 0. Con limites por test de
 * pocos segundos, un mutante que muere por senal (EXC) acaba como timeout
 * (TIME). PR_SET_DUMPABLE=0 hace que el kernel no genere el volcado y el
 * proceso muera al instante, como en la imagen Docker.
 *
 *   LD_PRELOAD=libpmt_nodump.so ctest -R ...
 *
 * native/env.sh lo exporta en LD_PRELOAD; el shim de cmocka hace lo mismo
 * (su LD_PRELOAD sustituye a este).
 */
#include <sys/prctl.h>

__attribute__((constructor)) static void pmt_nodump(void)
{
    prctl(PR_SET_DUMPABLE, 0, 0, 0, 0);
}
