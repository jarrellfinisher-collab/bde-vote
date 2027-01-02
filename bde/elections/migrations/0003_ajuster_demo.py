from datetime import timedelta

from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.db import migrations
from django.db.models import Q
from django.utils import timezone


def ajuster_demo(apps, schema_editor):
    if not getattr(settings, 'BDE_DEMO', False):
        return
    alias = schema_editor.connection.alias
    Election = apps.get_model('elections', 'Election')
    Inscription = apps.get_model('elections', 'InscriptionElectorale')
    Candidature = apps.get_model('campagnes', 'Candidature')
    Bulletin = apps.get_model('vote', 'Bulletin')
    Utilisateur = apps.get_model('comptes', 'Utilisateur')
    demos = Election.objects.using(alias).filter(titre='Élection du BDE (démonstration)')
    if not demos.exists():
        return
    if demos.count() != 1:
        raise ValueError('Élection de démonstration ambiguë, aucune modification effectuée.')
    demo = demos.get()
    if demo.statut != 'ouvert':
        raise ValueError('L’élection de démonstration doit être ouverte avant cet ajustement.')

    autres = Election.objects.using(alias).filter(titre__in=['exo', 'test']).exclude(pk=demo.pk)
    if (autres.exclude(statut='preparation').exists()
            or Candidature.objects.using(alias).filter(election__in=autres).exists()
            or Bulletin.objects.using(alias).filter(election__in=autres).exists()
            or Inscription.objects.using(alias).filter(election__in=autres, a_vote=True).exists()):
        raise ValueError('Une élection à retirer contient des données inattendues.')

    comptes = [('NEW04', 'new04@example.sn', 'Démo 4'), ('NEW05', 'new05@example.sn', 'Démo 5')]
    if Utilisateur.objects.using(alias).filter(
            Q(matricule__in=[c[0] for c in comptes]) | Q(email__in=[c[1] for c in comptes])).exists():
        raise ValueError('Un identifiant de démonstration est déjà utilisé.')

    autres.delete()
    maintenant = timezone.now()
    if demo.fin_vote < maintenant:
        demo.fin_vote = maintenant + timedelta(days=7)
        demo.save(using=alias, update_fields=['fin_vote'])
    for matricule, email, prenom in comptes:
        utilisateur = Utilisateur.objects.using(alias).create(
            matricule=matricule, email=email, nom='Diop', prenom=prenom,
            role='etudiant', password=make_password(None))
        Inscription.objects.using(alias).create(election=demo, electeur=utilisateur)


class Migration(migrations.Migration):
    dependencies = [
        ('elections', '0002_journalaudit'),
        ('comptes', '0002_double_authentification'),
        ('vote', '0001_initial'),
    ]
    operations = [migrations.RunPython(ajuster_demo, migrations.RunPython.noop)]
