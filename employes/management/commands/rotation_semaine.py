from django.core.management.base import BaseCommand
from employes.models import ShiftRequest, Employe
from datetime import date, timedelta

class Command(BaseCommand):
    help = "Transfère automatiquement les shifts de demain vers la journée actuelle (uniquement le dimanche)"

    def handle(self, *args, **options):
        today = date.today()

        # Vérifier si aujourd'hui est bien dimanche
        if today.weekday() != 6:  # 0 = lundi, 6 = dimanche
            self.stdout.write(self.style.WARNING("⏸️ Cette commande ne s'exécute que le dimanche."))
            return

        demain = today + timedelta(days=1)  # Calcul de demain (donc lundi)

        # Filtrer uniquement les ShiftRequest acceptées pour la semaine prochaine
        requests_demain = ShiftRequest.objects.filter(
            is_next_week=True,
            statut="ACCEPTE",
        )

        count = 0
        for req in requests_demain:
            employe = req.employe
            employe.shift = req.nouveau_shift
            employe.save()
            count += 1

            # Marquer comme appliqué pour éviter duplication
            req.is_next_week = False
            req.save()

        self.stdout.write(self.style.SUCCESS(
            f"✅ {count} shifts transférés pour demain ({demain.strftime('%A %d-%m-%Y')})."
        ))
