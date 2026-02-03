from django.db import models
from users.models import CustomUser
from django.conf import settings
from smart_selects.db_fields import ChainedForeignKey  # pip install django-smart-selects

from django.contrib.auth.models import User
from users.models import CustomUser
# ----------------------------
# Nouveau modèle Adresse
# ----------------------------
class Adresse(models.Model):
    nom = models.CharField(max_length=200, unique=True)

    def __str__(self):
        return self.nom


# ----------------------------
# Nouveau modèle Station
# ----------------------------
class Station(models.Model):
    nom = models.CharField(max_length=200)

    def __str__(self):
        return self.nom



# ----------------------------
# Employé (modifié)
# ----------------------------
class Employe(models.Model):
    SHIFT_CHOICES = (
    ('MATIN', 'Matin'),
    ('SOIR', 'Soir'),
    ('NUIT', 'Nuit'),
    ('MATIN12H', 'Matin 12h'),
    ('SOIR12H', 'Soir 12h'),
    ('ADMIN', 'Administratif (08:00 - 17:30)'),  
    ('CONGÉ', 'Congé'),  
    ('ANNULER', 'Annuler'),  
)


    matricule = models.CharField(max_length=20, unique=True)
    nom = models.CharField(max_length=50)
    prenom = models.CharField(max_length=50)

    # SUPPRIMER adresse
    # adresse = models.ForeignKey(Adresse, on_delete=models.SET_NULL, null=True, blank=True)

    # Garder seulement station
    station = models.ForeignKey(
        Station,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )

    chef = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name="employes")
    shift = models.CharField(max_length=10, choices=SHIFT_CHOICES, default='MATIN')

    def __str__(self):
        return f"{self.nom} {self.prenom} ({self.matricule}) - {self.shift}"


# ----------------------------
# Nouveau modèle : Commentaire Employé
# ----------------------------
class CommentaireEmploye(models.Model):
    employe = models.ForeignKey(
        Employe,
        on_delete=models.CASCADE,
        related_name='commentaires'
    )
    auteur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='commentaires_rediges'
    )
    commentaire = models.TextField()
    date_creation = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        auteur_nom = self.auteur.username if self.auteur else "Admin inconnu"
        return f"Commentaire de {auteur_nom} sur {self.employe.nom} {self.employe.prenom}"

# ----------------------------
# Notifications (inchangé)
# ----------------------------
class Notification(models.Model):
    SHIFT_CHANGE = 'shift_change'
    OTHER = 'other'

    TYPE_CHOICES = [
        (SHIFT_CHANGE, 'Modification de shift'),
        (OTHER, 'Autre'),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    message = models.TextField()
    type = models.CharField(max_length=50, choices=TYPE_CHOICES, default=OTHER)
    created_at = models.DateTimeField(auto_now_add=True)
    read = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.user.username}: {self.message[:20]}..."

class ShiftRequest(models.Model):
    employe = models.ForeignKey("Employe", on_delete=models.CASCADE)
    chef = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="shift_requests"
    )
    ancien_shift = models.CharField(max_length=50, blank=True, null=True)
    nouveau_shift = models.CharField(max_length=50)
    statut = models.CharField(
        max_length=20,
        choices=[("EN_ATTENTE", "En attente"), ("ACCEPTE", "Accepté"), ("REFUSE", "Refusé")],
        default="EN_ATTENTE"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    date_debut = models.DateField(null=True, blank=True)
    date_fin = models.DateField(null=True, blank=True)

    # ✅ Indique si cette demande concerne la semaine prochaine
    is_next_week = models.BooleanField(default=False)

    def __str__(self):
        return (
            f"{self.employe} ({self.ancien_shift} ➝ {self.nouveau_shift}) "
            f"du {self.date_debut} au {self.date_fin} - {self.statut}"
        )

class ProblemeRH(models.Model):
    employe = models.ForeignKey(
        "Employe",
        on_delete=models.CASCADE,
        related_name="problemes",
        null=True,      
        blank=True      
    )
    chef = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )
    message = models.TextField()
    date_signalement = models.DateTimeField(auto_now_add=True)
    statut = models.CharField(max_length=20, default="EN ATTENTE")

    def __str__(self):
        if self.employe:
            return f"Problème {self.employe.nom} {self.employe.prenom} ({self.date_signalement:%d-%m-%Y})"
        return f"Problème général ({self.date_signalement:%d-%m-%Y})"


