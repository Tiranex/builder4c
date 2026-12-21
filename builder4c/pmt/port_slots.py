"""Aislamiento de puertos entre ejecuciones de tests en paralelo.

Algunos proyectos (nng) registran sus tests con puertos TCP fijos
(`-p TEST_PORT=13000`, `compat_x 13440`) o los reparten con un fichero
contador por directorio de build (NUTS: `.nuts_ports`). Con varias versiones
y varios tests a la vez en la misma maquina, dos ejecuciones usan el mismo
puerto, una falla y el mutante sale KILLED sin serlo.

Cada ejecucion reserva una franja libre (`flock` sobre un fichero por franja;
el sistema libera el bloqueo aunque el proceso muera) y ejecuta el test con:

  * PMT_PORT        = ARG_BASE + franja * ARG_WIDTH, que sustituye al puerto
                      de los argumentos del test (TEST_PORT=N, o el unico
                      argumento numerico de los tests compat);
  * NUTS_PORT_FILE  = fichero propio de la franja, iniciado en
                      NUTS_BASE + franja * NUTS_WIDTH (nuts_next_port avanza
                      desde ahi dentro del rango 38000-40000 de nng).

Uso como envoltorio (lo genera `wrap`):

    python3 port_slots.py '<comando shell>'

Sin dependencias del paquete: se ejecuta como script en cada test.
"""

import os
import random
import re
import shlex
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import List

SLOT_DIR = os.environ.get("PMT_PORT_SLOT_DIR", "/tmp/pmt_port_slots")
SLOTS = 64
ARG_BASE, ARG_WIDTH = 20000, 40      # 20000-22559: fuera del rango efimero
NUTS_BASE, NUTS_WIDTH = 38000, 31    # nng solo acepta 38000-40000

# lo define isolate(): todos los puertos son del test, no hace falta reservar
ISOLATED_ENV = "PMT_NET_ISOLATED"

_TEST_PORT_RE = re.compile(r"^(TEST_PORT=)\d+$")


def wrap(cmd: str) -> str:
    """Comando shell que ejecuta `cmd` dentro de una franja de puertos."""
    return (f"{shlex.quote(sys.executable)} {shlex.quote(str(Path(__file__).resolve()))} "
            f"{shlex.quote(cmd)}")


def isolate(cmd: str) -> str:
    """Comando shell que ejecuta `cmd` en su propio espacio de red (bwrap
    --unshare-net): interfaz lo propia y todos los puertos libres. Tambien con
    su propio /tmp vacio (--tmpfs): los sockets Unix con ruta (nng: `ipc:///tmp/
    nng_ipc_test_<TEST_PORT>`, `/tmp/ipcsupp_test0`) estan en el sistema de
    ficheros y el espacio de red no los separa; con un /tmp comun, dos
    ejecuciones a la vez del mismo test chocaban y una fallaba.

    Las franjas solo separan unas ejecuciones de nng de otras: su rango
    (38000-40000) esta dentro del de puertos efimeros de Linux (32768-60999),
    asi que las conexiones de cualquier otro proceso, incluidas las cerradas
    que siguen en TIME-WAIT, pueden ocupar el puerto de un test y hacerlo
    fallar. bwrap devuelve el codigo del comando (128+n si muere por la senal
    n), con lo que el veredicto no cambia."""
    # el shim que evita los core dumps (docker/nodump.c) marca el proceso como
    # no volcable y entonces bwrap no puede crear el espacio: solo dentro
    preload = os.environ.get("LD_PRELOAD", "")
    inner = f"--setenv LD_PRELOAD {shlex.quote(preload)} " if preload else ""
    inner += f"--setenv {ISOLATED_ENV} 1 "
    return (f"exec env -u LD_PRELOAD bwrap --unshare-net --dev-bind / / --tmpfs /tmp --die-with-parent "
            f"{inner}/bin/sh -c {shlex.quote(cmd)}")


def isolation_works() -> bool:
    """False si falta bwrap o el sistema no le deja crear el espacio de red
    (p. ej. un contenedor sin permisos): con net_isolation, todos los tests
    saldrian rojos en la linea base."""
    try:
        return subprocess.run(isolate("true"), shell=True, capture_output=True,
                              timeout=30).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def isolate_test(cfg: dict, test_id: str, cmd: str) -> str:
    """`cmd` aislado si la configuracion lo pide (net_isolation) y el test no
    necesita la red de la maquina (host_network_tests, regex: tests que
    resuelven nombres o escuchan en una direccion que no es la de lo)."""
    if not cfg.get("net_isolation"):
        return cmd
    host = cfg.get("host_network_tests")
    if host and re.search(host, test_id):
        return cmd
    return isolate(cmd)


def port_args(args: List[str]) -> str:
    """Argumentos del test con el puerto fijo sustituido por $PMT_PORT
    (expandido por el shell al ejecutar). Solo se tocan TEST_PORT=N y un
    unico argumento numerico (tests compat de nng: `compat_bus 13480`)."""
    out = []
    lone_number = len(args) == 1 and args[0].isdigit() and int(args[0]) >= 1024
    for a in args:
        if _TEST_PORT_RE.match(a):
            out.append('"TEST_PORT=$PMT_PORT"')
        elif lone_number:
            out.append('"$PMT_PORT"')
        else:
            out.append(shlex.quote(a))
    return " ".join(out)


def _acquire():
    """(franja, fd con el bloqueo). Espera si las SLOTS estan ocupadas."""
    import fcntl                       # solo POSIX: import local
    os.makedirs(SLOT_DIR, exist_ok=True)
    while True:
        start = random.randrange(SLOTS)
        for i in range(SLOTS):
            k = (start + i) % SLOTS
            fd = os.open(os.path.join(SLOT_DIR, f"slot_{k}"), os.O_RDWR | os.O_CREAT, 0o600)
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return k, fd
            except OSError:
                os.close(fd)
        time.sleep(0.2)


def main(argv: List[str]) -> int:
    if len(argv) != 2:
        print("uso: port_slots.py '<comando>'", file=sys.stderr)
        return 2
    private = None
    if os.environ.get(ISOLATED_ENV):
        # red y /tmp propios (isolate): la franja 0 no choca con nadie
        k, (fd, private) = 0, tempfile.mkstemp(prefix="pmt_nuts_")
    else:
        k, fd = _acquire()
    env = dict(os.environ)
    env["PMT_PORT_SLOT"] = str(k)
    env["PMT_PORT"] = str(ARG_BASE + k * ARG_WIDTH)
    nuts_file = private or os.path.join(SLOT_DIR, f"nuts_{k}")
    with open(nuts_file, "w") as fh:
        fh.write(f"{NUTS_BASE + k * NUTS_WIDTH}\n")
    env["NUTS_PORT_FILE"] = nuts_file
    child = subprocess.Popen(["/bin/sh", "-c", argv[1]], env=env)

    def forward(sig, _frame):
        try:
            child.send_signal(sig)
        except ProcessLookupError:
            pass

    for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(s, forward)
    rc = child.wait()
    os.close(fd)                      # libera la franja
    if private:
        os.unlink(private)
    if rc < 0:                        # muerte por senal: se propaga igual
        import resource                # sin core del envoltorio (SIGABRT/SIGSEGV)
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        signal.signal(-rc, signal.SIG_DFL)
        os.kill(os.getpid(), -rc)
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv))
