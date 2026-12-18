# Copyright 2018 Camptocamp (https://www.camptocamp.com).
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html)

import os
from unittest.mock import patch

from odoo.tools.config import config as odoo_config

from odoo.addons.server_environment.uninstall import restore_env_managed_columns

from .. import server_env
from . import common


class TestEnv(common.ServerEnvironmentCase):
    @patch.dict(odoo_config.options, {"running_env": "whatever"})
    def test_running_env_from_options(self):
        server_env._load_running_env()
        self.assertEqual(odoo_config["running_env"], "whatever")

    @patch.dict(odoo_config.options, {"running_env": None})
    @patch.dict(os.environ, {"RUNNING_ENV": "dev"})
    def test_running_env_from_environ(self):
        server_env._load_running_env()
        self.assertEqual(odoo_config["running_env"], "dev")

    @patch.dict(odoo_config.options, {"running_env": None})
    @patch.dict(os.environ, {"ODOO_STAGE": "dev"})
    def test_odoosh_running_env_from_environ(self):
        server_env._load_running_env()
        self.assertEqual(odoo_config["running_env"], "dev")

    @patch.dict(odoo_config.options, {"running_env": "testing"})
    def test_value_retrieval(self):
        with self.set_config_dir("testfiles"):
            parser = server_env._load_config()
            val = parser.get("external_service.ftp", "user")
            self.assertEqual(val, "testing")
            val = parser.get("external_service.ftp", "host")
            self.assertEqual(val, "sftp.example.com")

    def test_restore_env_managed_columns_unknown_field(self):
        """Helper gracefully skips a field that doesn't exist on the model."""
        # Must not raise even when the field name doesn't exist.
        with self.assertLogs(
            "odoo.addons.server_environment.uninstall", level="WARNING"
        ):
            restore_env_managed_columns(
                self.env, "res.partner", ["__nonexistent_field_xyz__"]
            )

    def test_restore_env_managed_columns_no_fields(self):
        """Helper is a no-op when given an empty field list."""
        restore_env_managed_columns(self.env, "res.partner", [])
