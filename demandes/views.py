from django.shortcuts import render, get_object_or_404, redirect
from .models import Demande
from employes.models import Employe
from django.contrib.auth.decorators import login_required

@login_required
def liste_demandes(request):
    demandes = Demande.objects.filter(destinataire=request.user)
    return render(request, 'demandes/liste.html', {'demandes': demandes})

@login_required
def envoyer_demande(request, employe_id):
    employe = get_object_or_404(Employe, id=employe_id)

    # Vérifier si une demande en attente existe déjà
    existe = Demande.objects.filter(
        employe=employe,
        demandeur=request.user,
        statut="EN_ATTENTE"
    ).exists()

    if not existe:
        Demande.objects.create(
            employe=employe,
            demandeur=request.user,
            destinataire=employe.chef,
            statut="EN_ATTENTE"
        )

    return redirect('liste_employes')


@login_required
def traiter_demande(request, demande_id, action):
    demande = get_object_or_404(Demande, id=demande_id)

    if action == 'accepter':
        demande.statut = 'ACCEPTEE'
        # Met à jour le chef de l'employé
        employe = demande.employe
        employe.chef = demande.demandeur
        employe.save()
    else:
        demande.statut = 'REFUSEE'
    
    demande.save()
    return redirect('liste_demandes')

@login_required
def demandes_envoyees(request):
    demandes = Demande.objects.filter(demandeur=request.user)
    return render(request, 'demandes/envoyees.html', {'demandes': demandes})


@login_required
def liste_demandes_admin(request):
    # Si l'utilisateur est un admin, il voit toutes les demandes
    demandes = Demande.objects.all().select_related('employe', 'demandeur', 'destinataire')

    return render(request, 'demandes/liste_admin.html', {'demandes': demandes})
