# Copyright 2026 Camptocamp SA
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html)

from odoo.orm.model_classes import add_to_registry

from . import common


class TestPreserveNotEnvManagedData(common.ServerEnvironmentCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        from .fake_models import FakePartner

        add_to_registry(cls.registry, FakePartner)
        cls.registry._setup_models__(cls.env.cr, ["res.partner"])
        cls.registry.init_models(cls.env.cr, ["res.partner"], {"models_to_check": True})

    def setUp(self):
        super().setUp()
        # Deliberately not setting "city" here: writing it would already
        # populate x_city_env_default through the mixin's inverse method,
        # which would defeat the "no default yet" scenario below.
        self.partner = self.env["res.partner"].create({"name": "Test partner"})

    def _set_raw_city_column(self, value):
        """Bypass the ORM to simulate a stale/orphaned raw column value.

        Once a field is taken over by the mixin it becomes non-stored, so
        the ORM never reads or writes its physical column again. The column
        itself is never dropped though, so it can keep holding old data from
        before the field became server-env managed.
        """
        self.env.cr.execute(
            "UPDATE res_partner SET city = %s WHERE id = %s",
            (value, self.partner.id),
        )
        self.partner.invalidate_recordset(["city"])

    def test_preserve_rescues_value_when_no_default_yet(self):
        """Rescue the raw column value when there is no default yet.

        First-time adoption: no default stored yet, so the raw column
        value must be rescued into the new default field.
        """
        self._set_raw_city_column("Legacy Raw City")
        self.env["res.partner"]._preserve_not_env_managed_data(["city"])
        self.partner.invalidate_recordset()
        self.assertEqual(self.partner.x_city_env_default, "Legacy Raw City")
        self.assertEqual(self.partner.city, "Legacy Raw City")

    def test_preserve_does_not_overwrite_existing_default(self):
        """Do not overwrite a default value that is already set.

        A default already set (e.g. because the field was already
        server-env managed by another module before) must not be clobbered
        by a stale raw column value.
        """
        # Simulate the field having already been server-env managed: a
        # legitimate, up to date default is already stored.
        self.partner.write({"city": "Current Default City"})
        self.assertEqual(self.partner.x_city_env_default, "Current Default City")
        # The underlying (now unused) raw column still holds ancient data
        # from before the field became non-stored.
        self._set_raw_city_column("Ancient Stale City")
        self.env["res.partner"]._preserve_not_env_managed_data(["city"])
        self.partner.invalidate_recordset()
        self.assertEqual(self.partner.x_city_env_default, "Current Default City")
        self.assertEqual(self.partner.city, "Current Default City")

    def test_preserve_ignores_unknown_column(self):
        """Skip names without a raw column, still rescue the other fields."""
        self._set_raw_city_column("Legacy Raw City")
        self.env["res.partner"]._preserve_not_env_managed_data(
            ["field_not_a_column", "city"]
        )
        self.partner.invalidate_recordset()
        self.assertEqual(self.partner.x_city_env_default, "Legacy Raw City")
        self.assertEqual(
            self.partner.server_env_defaults, {"x_city_env_default": "Legacy Raw City"}
        )

    def test_preserve_does_not_leak_into_env_configured_field(self):
        """Keep reading from the environment when a config key is defined.

        When a config key is defined, the field must keep reading from
        the environment, regardless of any raw column value.
        """
        self._set_raw_city_column("Legacy Raw City")
        with self.load_config(public="[partner]\ncity = From Env\n"):
            self.env["res.partner"]._preserve_not_env_managed_data(["city"])
            self.partner.invalidate_recordset()
            self.assertEqual(self.partner.city, "From Env")

    def test_search_env_field_on_archived_record(self):
        """Archived records are found when the domain asks for them."""
        self.partner.write({"city": "Archived City", "active": False})
        Partner = self.env["res.partner"]
        domain = [("city", "=", "Archived City")]
        self.assertFalse(Partner.search(domain))
        self.assertEqual(
            Partner.search([("active", "=", False)] + domain), self.partner
        )
