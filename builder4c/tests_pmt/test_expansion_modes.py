"""Modos de expansion nuts (nng, acutest) y tinytest (libevent, regress).

    python3 -m unittest discover -s tests_pmt -v
"""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pmt.test_source_map import (  # noqa: E402
    direct_command,
    parse_acutest_listing,
    parse_ctest_json,
    parse_tinytest_listing,
    parse_tinytest_tables,
)
from pmt.verify_dataset import build_command  # noqa: E402

ACUTEST_LIST = """Unit tests:
  bus identity
  bus star
  bus validate peer
"""

TINYTEST_LIST = """Options are:
  -v, --verbose
  --list-tests
  Specify tests by name, or using a prefix ending with '..'
Known tests are:
    main/methods
    main/version
    http/basic
    iocp/bufferevent/test
"""

# tabla de regress.c tal como queda tras el preprocesador
PREPROCESSED = """
extern struct testcase_t main_testcases[];
struct testcase_t main_testcases[] = {
 { "methods", test_methods, (1<<0)|(1<<1), &basic_setup, ((void*)0) },
 { "simple_signal", run_legacy_test_fn, (1<<0)|(1<<5), &legacy_setup, test_simple_signal },
 { "evutil", run_legacy_test_fn, 1, &legacy_setup, (void *)&test_evutil },
 { "http_like", http_like_test, 0, &basic_setup, (void*)"arg,{x}" },
 { "add_file" "_sendfile", test_evbuffer_add_file, 0, &nil_setup, (void*)"sendfile" },
 { ((void*)0), ((void*)0), 0, ((void*)0), ((void*)0) }
};
"""


class Listings(unittest.TestCase):
    def test_acutest(self):
        self.assertEqual(parse_acutest_listing(ACUTEST_LIST),
                         ["bus identity", "bus star", "bus validate peer"])

    def test_tinytest(self):
        self.assertEqual(parse_tinytest_listing(TINYTEST_LIST),
                         ["main/methods", "main/version", "http/basic",
                          "iocp/bufferevent/test"])

    def test_tinytest_tables(self):
        self.assertEqual(parse_tinytest_tables(PREPROCESSED), {"main_testcases": {
            "methods": "test_methods",
            "simple_signal": "test_simple_signal",
            "evutil": "test_evutil",
            "http_like": "http_like_test",
            "add_file_sendfile": "test_evbuffer_add_file",
        }})


class EnvironmentAndCommands(unittest.TestCase):
    CTEST = {"kind": "ctestInfo", "version": {"major": 1, "minor": 0}, "tests": [
        {"name": "regress__EPOLL", "command": ["/b/bin/regress", "--quiet"],
         "properties": [{"name": "ENVIRONMENT",
                         "value": ["EVENT_NOSELECT=1", "EVENT_NOPOLL=1"]},
                        {"name": "WORKING_DIRECTORY", "value": "/b/test"}]},
        {"name": "nng.sp.bus.bus_test", "command": ["/b/src/bus_test"]},
    ]}

    def test_env_is_parsed_and_applied(self):
        tests = parse_ctest_json(json.dumps(self.CTEST))
        self.assertEqual(tests["regress__EPOLL"].env, ["EVENT_NOSELECT=1", "EVENT_NOPOLL=1"])
        cmd = direct_command(tests["regress__EPOLL"], "main/methods", "tinytest", 30)
        self.assertEqual(cmd, "cd /b/test && exec env EVENT_NOSELECT=1 EVENT_NOPOLL=1 "
                              "timeout -k 5 28 /b/bin/regress --timeout 58 main/methods")
        cmd = direct_command(tests["nng.sp.bus.bus_test"], "bus identity", "nuts", 30)
        self.assertEqual(cmd, "cd /b/src && exec timeout -k 5 28 /b/src/bus_test "
                              "'bus identity'")

    def test_verify_rebuilds_the_same_commands(self):
        cfg = {"test_expansion": "tinytest", "timeout_s": 30, "run_test_cmd": "ctest -R {test}"}
        cmds = {"regress__EPOLL": ["/b/bin/regress", "--quiet"]}
        wd = {"regress__EPOLL": "/b/test"}
        env = {"regress__EPOLL": ["EVENT_NOSELECT=1", "EVENT_NOPOLL=1"]}
        self.assertEqual(
            build_command(cfg, cmds, wd, "regress__EPOLL/main/methods", True, 0, env),
            direct_command(parse_ctest_json(json.dumps(self.CTEST))["regress__EPOLL"],
                           "main/methods", "tinytest", 30))
        cfg["test_expansion"] = "nuts"
        self.assertEqual(
            build_command(cfg, {"nng.sp.bus.bus_test": ["/b/src/bus_test"]}, {},
                          "nng.sp.bus.bus_test/bus identity", True, 0, {}),
            "cd /b/src && exec timeout -k 5 28 /b/src/bus_test 'bus identity'")


if __name__ == "__main__":
    unittest.main()
