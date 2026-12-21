"""Aislamiento de puertos (port_slots) para tests con puertos fijos (nng).

    python3 -m unittest discover -s tests_pmt -v
"""

import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
import unittest.mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pmt import port_slots  # noqa: E402
from pmt.port_slots import port_args, wrap  # noqa: E402
from pmt.test_source_map import parse_ctest_json, whole_test_command  # noqa: E402
from pmt.verify_dataset import build_command  # noqa: E402


class NetIsolation(unittest.TestCase):
    CFG = {"net_isolation": True, "host_network_tests": r"/resolve "}

    def test_solo_si_se_pide_y_no_necesita_la_red_de_la_maquina(self):
        self.assertEqual(port_slots.isolate_test({}, "a/b", "cmd"), "cmd")
        self.assertEqual(port_slots.isolate_test(self.CFG, "a/resolve x", "cmd"), "cmd")
        self.assertIn("--unshare-net", port_slots.isolate_test(self.CFG, "a/b", "cmd"))
        # /tmp propio: los sockets Unix con ruta no se separan con la red
        self.assertIn("--tmpfs /tmp", port_slots.isolate_test(self.CFG, "a/b", "cmd"))

    def test_el_shim_se_carga_solo_dentro(self):
        with unittest.mock.patch.dict(os.environ, {"LD_PRELOAD": "/x/nodump.so"}):
            cmd = port_slots.isolate("exit 3")
        self.assertTrue(cmd.startswith("exec env -u LD_PRELOAD bwrap "))
        self.assertIn("--setenv LD_PRELOAD /x/nodump.so", cmd)

    def test_detecta_si_bwrap_no_funciona(self):
        for cmd, ok in (("exit 1", False), ("exit 0", True)):
            with unittest.mock.patch.object(port_slots, "isolate", return_value=cmd):
                self.assertEqual(port_slots.isolation_works(), ok)


class PortArgs(unittest.TestCase):
    def test_convey_test_port(self):
        self.assertEqual(port_args(["-v", "-p", "TEST_PORT=13000"]),
                         '-v -p "TEST_PORT=$PMT_PORT"')

    def test_compat_lone_number(self):
        self.assertEqual(port_args(["13440"]), '"$PMT_PORT"')

    def test_other_numbers_untouched(self):
        # inproc_thr 1400 10000: tamano y cuenta, no son puertos
        self.assertEqual(port_args(["1400", "10000"]), "1400 10000")
        self.assertEqual(port_args(["-t", "-v"]), "-t -v")
        self.assertEqual(port_args(["5"]), "5")


class Commands(unittest.TestCase):
    CTEST = {"kind": "ctestInfo", "version": {"major": 1, "minor": 0}, "tests": [
        {"name": "nng.tcp", "command": ["/b/tests/tcp", "-v", "-p", "TEST_PORT=13300"],
         "properties": [{"name": "WORKING_DIRECTORY", "value": "/b/tests"}]},
        {"name": "nng.sp.bus.bus_test", "command": ["/b/src/bus_test", "-t", "-v"]},
    ]}

    def test_whole_test_command(self):
        ct = parse_ctest_json(json.dumps(self.CTEST))["nng.tcp"]
        self.assertEqual(
            whole_test_command(ct.command, ct.working_dir, ct.env, 30),
            'cd /b/tests && exec timeout -k 5 28 /b/tests/tcp -v -p "TEST_PORT=$PMT_PORT"')
        # build de cobertura: mismo test con el binario del otro build
        self.assertEqual(
            whole_test_command(ct.command, ct.working_dir, ct.env, 30, "/b", "/c"),
            'cd /c/tests && exec timeout -k 5 28 /c/tests/tcp -v -p "TEST_PORT=$PMT_PORT"')

    def test_verify_matches_runner(self):
        cfg = {"test_expansion": "nuts", "timeout_s": 30, "port_isolation": True,
               "run_test_cmd": "ctest -R {test}"}
        cmds = {t["name"]: t["command"] for t in self.CTEST["tests"]}
        wd = {"nng.tcp": "/b/tests"}
        ct = parse_ctest_json(json.dumps(self.CTEST))["nng.tcp"]
        self.assertEqual(build_command(cfg, cmds, wd, "nng.tcp", False, 0, {}),
                         wrap(whole_test_command(ct.command, ct.working_dir, [], 30)))
        # con el limite por test de la mutacion (test_timeouts.csv)
        self.assertEqual(build_command(cfg, cmds, wd, "nng.tcp", False, 7, {}),
                         wrap(whole_test_command(ct.command, ct.working_dir, [], 9)))
        sub = build_command(cfg, cmds, {}, "nng.sp.bus.bus_test/bus identity", True, 0, {})
        self.assertTrue(sub.startswith(wrap("")[:-2]))
        self.assertIn("bus identity", sub)

    def test_without_isolation_unchanged(self):
        cfg = {"test_expansion": "nuts", "timeout_s": 30, "run_test_cmd": "ctest -R {test}"}
        self.assertEqual(build_command(cfg, {"nng.tcp": ["/b/tests/tcp"]}, {}, "nng.tcp",
                                       False, 0, {}),
                         "ctest -R '^nng\\.tcp$'")


@unittest.skipUnless(os.name == "posix", "flock y /bin/sh")
class Wrapper(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["PMT_PORT_SLOT_DIR"] = self.tmp.name
        port_slots.SLOT_DIR = self.tmp.name

    def tearDown(self):
        os.environ.pop("PMT_PORT_SLOT_DIR", None)
        self.tmp.cleanup()

    def run_wrapped(self, cmd):
        return subprocess.run(wrap(cmd), shell=True, capture_output=True, text=True)

    def test_env_and_exit_code(self):
        r = self.run_wrapped('echo "$PMT_PORT $(cat $NUTS_PORT_FILE)"; exit 3')
        self.assertEqual(r.returncode, 3)
        port, nuts = map(int, r.stdout.split())
        self.assertEqual((port - port_slots.ARG_BASE) % port_slots.ARG_WIDTH, 0)
        self.assertTrue(38000 <= nuts < 40000)

    def test_signal_is_propagated(self):
        r = self.run_wrapped("kill -ABRT $$")
        self.assertNotEqual(r.returncode, 0)
        self.assertTrue(r.returncode < 0 or r.returncode >= 128)

    def test_concurrent_runs_get_distinct_slots(self):
        procs = [subprocess.Popen(wrap('echo $PMT_PORT; sleep 1'), shell=True,
                                  stdout=subprocess.PIPE, text=True) for _ in range(8)]
        ports = [int(p.communicate()[0]) for p in procs]
        self.assertEqual(len(set(ports)), 8)

    def test_slot_released_after_run(self):
        t0 = time.time()
        for _ in range(port_slots.SLOTS + 3):   # mas ejecuciones que franjas
            self.assertEqual(self.run_wrapped("true").returncode, 0)
        self.assertLess(time.time() - t0, 60)


if __name__ == "__main__":
    unittest.main()
