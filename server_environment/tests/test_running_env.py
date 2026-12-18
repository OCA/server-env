# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html)
import os
import tempfile
from unittest.mock import patch

from odoo.tools.config import config as odoo_config

from odoo.addons.server_environment import server_env

from .common import ServerEnvironmentCase


class TestRunningEnvFromRcfile(ServerEnvironmentCase):
    def _write_rcfile(self, content):
        fd, path = tempfile.mkstemp(suffix=".conf")
        with os.fdopen(fd, "w") as rcfile:
            rcfile.write(content)
        self.addCleanup(os.remove, path)
        return path

    def _load_running_env(self, rcfile_content, running_env=None, **env_vars):
        rcfile = self._write_rcfile(rcfile_content)
        options = {"config": rcfile, "running_env": running_env}
        with (
            patch.dict(odoo_config.options, options),
            self.set_env_variables(**env_vars),
        ):
            server_env._load_running_env()
            return odoo_config["running_env"]

    def test_section(self):
        rcfile = "[options]\n\n[server_environment]\nrunning_env = prod\n"
        self.assertEqual(self._load_running_env(rcfile), "prod")

    def test_section_wins(self):
        """The section wins over [options] and the environment variables"""
        rcfile = "[server_environment]\nrunning_env = prod\n"
        running_env = self._load_running_env(
            rcfile, running_env="dev", RUNNING_ENV="preprod"
        )
        self.assertEqual(running_env, "prod")

    def test_options_still_supported(self):
        running_env = self._load_running_env(
            "[options]\n", running_env="dev", RUNNING_ENV="preprod"
        )
        self.assertEqual(running_env, "dev")

    def test_environment_variable(self):
        running_env = self._load_running_env("[options]\n", RUNNING_ENV="preprod")
        self.assertEqual(running_env, "preprod")

    def test_section_not_in_config(self):
        """The section is not read as configuration of the models"""
        rcfile = self._write_rcfile(
            "[server_environment]\nrunning_env = prod\n\n[section]\nfoo = bar\n"
        )
        with (
            patch.dict(odoo_config.options, {"config": rcfile}),
            self.set_config_dir(None),
            self.set_env_variables(),
        ):
            parser = server_env._load_config()
        self.assertNotIn("server_environment", parser)
        self.assertEqual(parser.get("section", "foo"), "bar")
