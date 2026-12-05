"""Verify snap-specific behavior in patched Home Assistant source."""

import ast
import asyncio
import logging
import os
from pathlib import Path
import platform
import site
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


def load_function(path, name, namespace):
    tree = ast.parse(path.read_text(), filename=str(path))
    function = next(
        node for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name
    )
    module = ast.Module(
        body=[ast.ImportFrom(module="__future__", names=[ast.alias(name="annotations")], level=0), function],
        type_ignores=[],
    )
    exec(compile(ast.fix_missing_locations(module), str(path), "exec"), namespace)
    return namespace[name]


class SnapPatchBehaviorTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = Path(os.environ["HA_SOURCE_PATH"]) / "homeassistant"
        package = source / "util" / "package.py"
        cls.namespace = {
            "os": os,
            "site": site,
            "sys": sys,
            "_LOGGER": logging.getLogger(__name__),
            "_UV_ENV_PYTHON_VARS": ("UV_SYSTEM_PYTHON", "UV_PYTHON"),
            "is_virtual_env": lambda: True,
            "_install": Mock(return_value=None),
        }
        load_function(package, "is_snap_env", cls.namespace)
        load_function(package, "install_package", cls.namespace)
        cls.system_info_path = source / "helpers" / "system_info.py"

    def test_detects_snap_environment(self):
        with patch.dict(os.environ, {"SNAP": "/snap/home-assistant/current"}, clear=True):
            self.assertTrue(self.namespace["is_snap_env"]())
        with patch.dict(os.environ, {}, clear=True):
            self.assertFalse(self.namespace["is_snap_env"]())

    def test_installs_into_user_site_in_snap_venv(self):
        installer = self.namespace["_install"]
        installer.reset_mock()
        with (
            patch.dict(os.environ, {"SNAP": "/snap/home-assistant/current"}, clear=True),
            patch.object(site, "getusersitepackages", return_value="/snap/data/deps/site-packages"),
        ):
            self.assertTrue(self.namespace["install_package"]("example"))
        args = installer.call_args.args[0]
        self.assertEqual(args[args.index("--target") + 1], "/snap/data/deps/site-packages")

    def test_non_snap_venv_does_not_override_install_target(self):
        installer = self.namespace["_install"]
        installer.reset_mock()
        with patch.dict(os.environ, {}, clear=True):
            self.assertTrue(self.namespace["install_package"]("example"))
        self.assertNotIn("--target", installer.call_args.args[0])

    def test_system_info_reports_snap(self):
        namespace = {
            "platform": platform,
            "current_version": "1.0.0",
            "is_hassio": lambda hass: False,
            "is_virtual_env": lambda: True,
            "is_docker_env": lambda: False,
            "is_snap_env": lambda: True,
            "cached_get_user": lambda: "test",
        }
        get_info = load_function(self.system_info_path, "async_get_system_info", namespace)
        hass = SimpleNamespace(config=SimpleNamespace(time_zone="UTC"))
        with patch.object(platform, "system", return_value="Linux"):
            result = asyncio.run(get_info(hass))
        self.assertTrue(result["snap"])
        self.assertEqual(result["installation_type"], "Home Assistant Snap")


if __name__ == "__main__":
    unittest.main()
