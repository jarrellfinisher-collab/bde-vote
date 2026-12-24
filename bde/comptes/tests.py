

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings


class DemoDataTests(TestCase):
    @override_settings(DEBUG=False)
    def test_refuse_hors_mode_debug(self):
        with self.assertRaises(CommandError):
            call_command("demo_data")

    @override_settings(DEBUG=True)
    def test_demo_en_mode_debug_ne_touche_pas_aux_bulletins(self):
        from vote.models import Bulletin
        call_command("demo_data", "--ouvert", stdout=__import__("io").StringIO())
        self.assertEqual(Bulletin.objects.count(), 0)
