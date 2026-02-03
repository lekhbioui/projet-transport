from django.urls import path
from . import views

urlpatterns = [
    # Liste des demandes reçues (destinataire = user connecté)
    path('', views.liste_demandes, name='liste_demandes'),

    # Liste des demandes envoyées (demandeur = user connecté)
    path('envoyees/', views.demandes_envoyees, name='demandes_envoyees'),

    # Créer une nouvelle demande
    path('envoyer/<int:employe_id>/', views.envoyer_demande, name='envoyer_demande'),

    # Traiter une demande (accepter/refuser)
    path('traiter/<int:demande_id>/<str:action>/', views.traiter_demande, name='traiter_demande'),

     path('liste_admin/', views.liste_demandes_admin, name='liste_demandes_admin'),
]
