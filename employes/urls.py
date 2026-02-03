from django.urls import path
from . import views

urlpatterns = [
    path('employes/', views.liste_employes, name='liste_employes'),
    path('modifier_shift/<int:employe_id>/', views.modifier_shift, name='modifier_shift'),
    path('modifier-shift-multiple/', views.modifier_shift_multiple, name='modifier_shift_multiple'),
    path('rechercher/', views.rechercher_employe, name='rechercher_employe'),
    path('export/excel/', views.export_employes_excel, name='export_employes_excel'),
    # path("chefs/", views.liste_chefs, name="liste_chefs"),
    path("chefs/export/", views.export_chefs_excel, name="export_chefs_excel"),
    path('plan-semaine-prochaine/', views.plan_semaine_prochaine, name='plan_semaine_prochaine'),
    path("problemes-rh/", views.liste_problemes_rh, name="liste_problemes_rh"),
    path("signaler-probleme-rh/", views.signaler_probleme_rh, name="signaler_probleme_rh"),
    path("chefs/", views.choix_chefs, name="choix_chefs"),  # page de choix
    # urls.py
path("chefs/liste/", views.liste_chefs, name="liste_chefs"),  # liste chefs semaine courante
path("chefs/liste_semaine_prochaine/", views.liste_chefs_semaine_prochaine, name="liste_chefs_semaine_prochaine"),
path("chefs/liste_semaine_prochaine/export/", views.export_chefs_semaine_prochaine_excel, name="export_chefs_semaine_prochaine_excel"),
path("shift-requests/", views.liste_shift_requests, name="liste_shift_requests"),
    
    path("shift-requests/action/", views.action_shift_requests, name="action_shift_requests"),


path('employe/<int:employe_id>/commentaire/', views.ajouter_commentaire, name='ajouter_commentaire'),

path("rh/", views.admin_gestion_employes, name="admin_gestion_employes"),
path('employe/ajouter/', views.ajouter_employe, name='ajouter_employe'),
    path('employe/<int:employe_id>/modifier/', views.modifier_employe, name='modifier_employe'),
    path('employe/<int:employe_id>/supprimer/', views.supprimer_employe, name='supprimer_employe'),
    path('ajouter/', views.ajouter_employe, name='ajouter_employe'),

path('plan_demanche/', views.plan_demanche, name='plan_demanche'),
path('plan_dimanche_rh/', views.plan_dimanche_rh, name='plan_dimanche_rh'),
path('plan/dimanche/rh/export/', views.export_plan_dimanche_rh_excel, name='export_plan_dimanche_rh_excel'),

path('employe/<int:employe_id>/commentaires/', views.ajouter_commentaire, name='ajouter_commentaire'),
    path('commentaire/<int:commentaire_id>/supprimer/', views.supprimer_commentaire, name='supprimer_commentaire'),
    path('export_shift_requests_excel/', views.export_shift_requests_excel, name='export_shift_requests_excel'),
      path('export-problemes-excel/', views.export_problemes_excel, name='export_problemes_excel'),

]
