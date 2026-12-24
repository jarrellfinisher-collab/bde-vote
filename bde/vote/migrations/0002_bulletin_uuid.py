"""Identifiant des bulletins : entier séquentiel -> UUID aléatoire (secret du vote).

Un entier séquentiel révèle l'ordre de dépôt des bulletins. La migration est volontairement
refusée si des bulletins existent déjà : on ne détruit jamais de suffrages.
"""
import uuid

import django.db.models.deletion
from django.db import migrations, models


def refuser_si_bulletins(apps, schema_editor):
    if apps.get_model("vote", "Bulletin").objects.exists():
        raise RuntimeError(
            "Migration refusée : des bulletins existent déjà. Exportez/archivez-les avant de changer "
            "leur identifiant (aucun suffrage ne doit être détruit automatiquement).")


class Migration(migrations.Migration):

    dependencies = [
        ("campagnes", "0002_initial"),
        ("elections", "0002_journalaudit"),
        ("vote", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(refuser_si_bulletins, migrations.RunPython.noop),
        migrations.DeleteModel(name="Bulletin"),
        migrations.CreateModel(
            name="Bulletin",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("candidature", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT,
                                                  related_name="bulletins", to="campagnes.candidature")),
                ("election", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,
                                               related_name="bulletins", to="elections.election")),
            ],
        ),
    ]
