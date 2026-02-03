from django.db import models
from users.models import CustomUser
from employes.models import Employe

class Demande(models.Model):
    STATUT_CHOICES = (
        ('EN_ATTENTE', 'En attente'),
        ('ACCEPTEE', 'Acceptée'),
        ('REFUSEE', 'Refusée'),
    )

    employe = models.ForeignKey(Employe, on_delete=models.CASCADE)
    demandeur = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name="demandes_envoyees")
    destinataire = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name="demandes_recues")
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default='EN_ATTENTE')
    date_demande = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Demande {self.employe} de {self.demandeur} à {self.destinataire}"
