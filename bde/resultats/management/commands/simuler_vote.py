"""Simule rapidement un scrutin : fait voter automatiquement une partie des électeurs (développement uniquement).

Chaque vote passe par le MÊME service que le vote réel (`vote.services.enregistrer_vote`) : mêmes règles
(inscription, un seul vote, plage horaire, choix valide), même transaction, aucun lien électeur/bulletin,
aucune entrée de journal. Seule la saisie à la main est remplacée.

  python manage.py simuler_vote                          # démo (créée si absente), 75 % de participation
  python manage.py simuler_vote --taux 90 --publier      # puis clôture et publication des résultats
  python manage.py simuler_vote --recommencer --publier  # repart d'une démonstration neuve
"""
import random

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

from elections import services as services_elections
from elections.models import Election, InscriptionElectorale
from resultats.views import depouiller
from vote import services as services_vote


class Command(BaseCommand):
    help = "Simule un scrutin : fait voter automatiquement des électeurs (DJANGO_DEBUG=True uniquement)."

    def add_arguments(self, parser):
        parser.add_argument("--taux", type=int, default=75, help="Participation visée, en %% des inscrits (défaut 75).")
        parser.add_argument("--election", type=int, help="Numéro de l'élection (défaut : la plus récente).")
        parser.add_argument("--graine", type=int, help="Graine aléatoire (résultats reproductibles).")
        parser.add_argument("--recommencer", action="store_true", help="Réinitialise la démonstration avant de simuler.")
        parser.add_argument("--cloturer", action="store_true", help="Clôture le vote après la simulation.")
        parser.add_argument("--publier", action="store_true", help="Clôture puis publie les résultats.")

    def handle(self, *args, **o):
        if not (settings.DEBUG or settings.BDE_DEMO):
            raise CommandError("Commande réservée au développement (DJANGO_DEBUG=True) ou à un site de démonstration (BDE_DEMO=True) : elle fabrique des votes.")
        if not 0 <= o["taux"] <= 100:
            raise CommandError("--taux doit être compris entre 0 et 100.")
        if o["recommencer"]:
            call_command("demo_data", "--reinitialiser", "--ouvert", stdout=self.stdout)
        elif not Election.objects.exists():
            call_command("demo_data", "--ouvert", stdout=self.stdout)

        election = (Election.objects.filter(pk=o["election"]).first() if o["election"]
                    else Election.objects.order_by("-debut_vote").first())
        if election is None:
            raise CommandError("Élection introuvable.")
        if election.statut == Election.Statut.PREPARATION:
            r = services_elections.changer_statut(election.pk, "ouvrir")
            self.stdout.write(("Ouverture du vote : " if r.ok else "Ouverture impossible : ") + r.message)
            if not r.ok:
                raise CommandError(r.message)
            election.refresh_from_db()

        if election.statut == Election.Statut.OUVERT:
            self._faire_voter(election, o)
        else:
            self.stdout.write(f"Le vote est {election.get_statut_display().lower()} : aucun vote simulé.")

        if o["cloturer"] or o["publier"]:
            election.refresh_from_db()
            if election.statut == Election.Statut.OUVERT:
                self.stdout.write("Clôture : " + services_elections.changer_statut(election.pk, "clore").message)
            election.refresh_from_db()
            if o["publier"] and election.statut == Election.Statut.CLOS:
                self.stdout.write("Publication : " + services_elections.changer_statut(election.pk, "publier").message)
        self._resume(election)

    def _faire_voter(self, election, o):
        rng = random.Random(o["graine"])
        listes = list(election.candidatures.filter(statut="validee"))
        poids = [rng.uniform(0.6, 3.0) for _ in listes] + [0.12 * len(listes)]   # le dernier poids : vote blanc
        choix_possibles = [str(c.pk) for c in listes] + ["blanc"]
        inscrits = InscriptionElectorale.objects.filter(election=election)
        total = inscrits.count()
        deja = inscrits.filter(a_vote=True).count()
        a_faire = max(0, round(total * o["taux"] / 100) - deja)
        # les comptes non activés (NEW01-03) restent disponibles pour montrer « Créer mon compte » puis le vote
        candidats = [i for i in inscrits.filter(a_vote=False).select_related("electeur") if i.electeur.has_usable_password()]
        rng.shuffle(candidats)
        reussis = refuses = 0
        for inscription in candidats[:a_faire]:
            choix = rng.choices(choix_possibles, weights=poids)[0]
            try:
                services_vote.enregistrer_vote(election.pk, inscription.electeur, choix)
                reussis += 1
            except services_vote.VoteRefuse as refus:
                refuses += 1
                if refus.code == "ferme":
                    raise CommandError("Le vote est hors de sa plage horaire : relancez avec --recommencer.")
        self.stdout.write(f"{reussis} vote(s) simulé(s) sur {total} inscrits (déjà votants : {deja}"
                          + (f", refusés : {refuses}" if refuses else "") + ").")

    def _resume(self, election):
        election.refresh_from_db()
        r = depouiller(election)
        self.stdout.write(self.style.SUCCESS(f"\nÉlection « {election.titre} » — {election.get_statut_display()}"))
        self.stdout.write(f"  Participation : {r['votants']} / {r['inscrits']} ({r['participation']} %)")
        if election.statut in (Election.Statut.CLOS, Election.Statut.PUBLIE):
            for ligne in r["lignes"]:
                self.stdout.write(f"  {ligne['candidature'].nom:<14}{ligne['voix']:>4} voix  {ligne['pct']:>5} %")
            self.stdout.write(f"  {'Vote blanc':<14}{r['blancs']:>4} voix  {r['pct_blancs']:>5} %")
            self.stdout.write(f"\nRésultats : http://127.0.0.1:8000/resultats/{election.pk}/  (connexion en ADMIN01)")
        else:
            restants = list(InscriptionElectorale.objects.filter(election=election, a_vote=False)
                            .order_by("electeur__matricule").values_list("electeur__matricule", flat=True)[:5])
            if restants:
                self.stdout.write("  Pas encore voté (pour tester à la main) : " + ", ".join(restants) + " / Demo-Passw0rd!")
            self.stdout.write("  (les résultats restent masqués tant que le vote n'est pas clôturé)")
            self.stdout.write("  Pour clôturer et publier : python manage.py simuler_vote --publier")
