from odoo.orm.model_classes import add_to_registry
from odoo.tests import Form, tagged

from . import common

CONFIG = """
[external_service.ftp1]
host=sftp.example.com
user=foo
password=bar

[external_service.ftp2]
host=sftp2.example.com
user=monty
password=python

[external_service.ftp3]
host=sftp3.example.com
user=monty
"""


# Test need to be run post install otherwise the _register_hook is not called yet
@tagged("post_install", "-at_install")
class TestEnv(common.ServerEnvironmentCase):
    def setUp(self):
        super().setUp()
        from .models import ExternalService

        add_to_registry(self.registry, ExternalService)
        self.registry._setup_models__(self.env.cr, ["external.service"])
        self.registry.init_models(
            self.env.cr, ["external.service"], {"models_to_check": True}
        )

    def _create_service(self, **values):
        service = self.env["external.service"].create(
            {"name": "ftp", "description": "Description ftp", **values}
        )
        service.invalidate_recordset()
        return service

    def test_create_value_wins_over_default(self):
        service = self._create_service(port=2121, passive=False)
        self.assertEqual(service.port, 2121)
        self.assertFalse(service.passive)

    def test_create_without_value_uses_default(self):
        service = self._create_service()
        self.assertEqual(service.port, 21)
        self.assertTrue(service.passive)

    def test_create_default_kept_when_key_in_config(self):
        """The default is still stored when the config provides the value"""
        with self.load_config(public="[external_service]\nport=990\n"):
            service = self._create_service()
            self.assertEqual(service.port, 990)
        service.invalidate_recordset()
        self.assertEqual(service.port, 21)

    def test_new_form_shows_default(self):
        """``host`` has no default: computing it must not reset ``port``"""
        fields_spec = {"host": {}, "port": {}}
        result = self.env["external.service"].onchange({}, [], fields_spec)
        self.assertEqual(result["value"]["port"], 21)

    def test_new_form_shows_custom_default(self):
        """Defaults from the context and ir.default are used in a new form"""
        fields_spec = {"host": {}, "port": {}}
        self.env["ir.default"].set("external.service", "port", 2222)
        service_model = self.env["external.service"]
        result = service_model.onchange({}, [], fields_spec)
        self.assertEqual(result["value"]["port"], 2222)
        service_model = service_model.with_context(default_port=2323)
        result = service_model.onchange({}, [], fields_spec)
        self.assertEqual(result["value"]["port"], 2323)

    def test_new_form_save(self):
        with Form(self.env["external.service"]) as form:
            form.name = "ftp"
            form.description = "Description ftp"
            self.assertEqual(form.port, 21)
            self.assertTrue(form.passive)
            form.passive = False
            form.host = "localhost"
        service = form.record
        service.invalidate_recordset()
        self.assertEqual(service.port, 21)
        self.assertFalse(service.passive)
        self.assertEqual(service.host, "localhost")

    def test_load_config(self):
        ftp1 = self.env["external.service"].create(
            {
                "name": "ftp1",
                "description": "Description ftp1",
                "host": "localhost1",
                "user": "user1",
                "password": "pass1",
            }
        )
        ftp2 = self.env["external.service"].create(
            {
                "name": "ftp2",
                "description": "Description ftp2",
                "host": "localhost2",
                "user": "user2",
                "password": "pass2",
            }
        )
        ftp3 = self.env["external.service"].create(
            {
                "name": "ftp3",
                "description": "Description ftp3",
                "host": "localhost3",
                "user": "user3",
            }
        )
        ftp1.invalidate_recordset()
        ftp2.invalidate_recordset()
        ftp3.invalidate_recordset()
        with self.load_config(public=CONFIG):
            self.assertEqual(ftp1.name, "ftp1")
            self.assertEqual(ftp1.description, "Description ftp1")
            self.assertEqual(ftp1.host, "sftp.example.com")
            self.assertEqual(ftp1.user, "foo")
            self.assertEqual(ftp1.password, "bar")

            self.assertEqual(ftp2.name, "ftp2")
            self.assertEqual(ftp2.description, "Description ftp2")
            self.assertEqual(ftp2.host, "sftp2.example.com")
            self.assertEqual(ftp2.user, "monty")
            self.assertEqual(ftp2.password, "python")

            self.assertEqual(ftp3.name, "ftp3")
            self.assertEqual(ftp3.description, "Description ftp3")
            self.assertEqual(ftp3.host, "sftp3.example.com")
            self.assertEqual(ftp3.user, "monty")
            self.assertEqual(ftp3.password, "computed_password")

            ExternalService = self.env["external.service"]
            self.assertEqual(
                ExternalService.search([("host", "=", "sftp.example.com")]), ftp1
            )
            self.assertEqual(
                ExternalService.search([("host", "!=", "sftp.example.com")]),
                ftp2 + ftp3,
            )

            with Form(ftp1) as f:
                f.description = "New description"
                with self.assertRaisesRegex(
                    AssertionError, "can't write on readonly field 'host'"
                ):
                    f.host = "newhost"
                with self.assertRaisesRegex(
                    AssertionError, "can't write on readonly field 'user'"
                ):
                    f.user = "newuser"
                with self.assertRaisesRegex(
                    AssertionError, "can't write on readonly field 'password'"
                ):
                    f.password = "newpass"
