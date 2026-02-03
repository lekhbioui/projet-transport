from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.db.models import Q, Exists, OuterRef, Case, When, IntegerField
from django.http import HttpResponse
from django.core.mail import send_mail
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib import messages
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_exempt

from datetime import date, datetime, timedelta

import openpyxl

from .models import Employe, Notification, ShiftRequest, ProblemeRH, CommentaireEmploye
from .forms import ShiftForm, CommentaireEmployeForm, EmployeForm
from demandes.models import Demande

User = get_user_model()

# Tri de statut: EN_ATTENTE en premier, puis ACCEPTE, puis REFUSE
# views.py

from datetime import date, timedelta, datetime

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.mail import send_mail
from django.db.models import Q, Case, When, IntegerField
from django.shortcuts import get_object_or_404, redirect, render

from .forms import ShiftForm
from .models import Employe, ShiftRequest


# Classement des demandes par statut
STATUS_ORDER = Case(
    When(statut="EN_ATTENTE", then=0),
    When(statut="ACCEPTE", then=1),
    When(statut="REFUSE", then=2),
    default=3,
    output_field=IntegerField(),
)


# --------------- Helpers ---------------

def get_week_bounds(ref: date, semaine: str = "courante"):
    """Retourne (lundi, dimanche) pour la semaine courante ou prochaine."""
    lundi_courant = ref - timedelta(days=ref.weekday())  # lundi courant
    if semaine == "prochaine":
        start = lundi_courant + timedelta(days=7)
    else:
        start = lundi_courant
    end = start + timedelta(days=6)
    return start, end


def resolve_semaine_cible(request, default="courante"):
    """
    Cherche la semaine cible dans POST, puis GET, puis déduit "prochaine"
    si le referer est la page du plan de la semaine prochaine.
    """
    semaine = request.POST.get("semaine") or request.GET.get("semaine")
    if not semaine:
        ref = request.META.get("HTTP_REFERER", "")
        if "plan_semaine_prochaine" in ref:
            semaine = "prochaine"
    return semaine or default


def parse_date_safe(value: str):
    if not value:
        return None
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    return None

from django.utils.dateparse import parse_date
# ----------------------------
# 🧑‍🤝‍ Liste des employés (semaine courante)
# ----------------------------
def get_week_bounds(target_date=None, semaine_type="courante"):
    """Renvoie le lundi et le dimanche de la semaine cible."""
    today = target_date or date.today()
    start_week = today - timedelta(days=today.weekday())
    if semaine_type == "prochaine":
        start_week += timedelta(days=7)
    end_week = start_week + timedelta(days=6)
    return start_week, end_week

def get_sunday_of_week(target_date=None):
    """Renvoie le dimanche de la semaine de target_date."""
    _, end_week = get_week_bounds(target_date)
    return end_week

@login_required
def liste_employes(request):
    query = request.GET.get('q', '').strip() or None
    employes = Employe.objects.filter(chef=request.user)

    if query:
        employes = employes.filter(
            Q(matricule__iexact=query) |
            Q(nom__icontains=query) |
            Q(prenom__icontains=query)
        )

    # Lecture de la plage de dates depuis GET
    date_debut_str = request.GET.get('date_debut')
    date_fin_str = request.GET.get('date_fin')
    periode_debut = parse_date(date_debut_str) if date_debut_str else None
    periode_fin = parse_date(date_fin_str) if date_fin_str else None

    # Fallback sur semaine courante si non fournie
    if not (periode_debut and periode_fin):
        periode_debut, periode_fin = get_week_bounds(date.today(), "courante")

    # Déterminer le dimanche de la semaine pour l'isoler
    dimanche_date = get_sunday_of_week(periode_debut)

    # Préparer les données pour chaque employé
    for e in employes:
        # ShiftRequest pour la semaine (hors dimanche)
        e.shiftrequest_selectionnee = ShiftRequest.objects.filter(
            employe=e,
            chef=request.user,
            date_debut__lte=periode_fin,
            date_fin__gte=periode_debut
        ).exclude(
            date_debut=dimanche_date,
            date_fin=dimanche_date
        ).order_by(STATUS_ORDER, '-created_at').first()

        # 3 derniers commentaires
        e.commentaires_recents = e.commentaires.all().order_by('-date_creation')[:3]

    semaine_affichee = periode_debut.isocalendar()[1]
    periode_affichee = f"{periode_debut.strftime('%d-%m-%Y')} ➝ {periode_fin.strftime('%d-%m-%Y')}"

    return render(request, 'employes/liste.html', {
        'employes': employes,
        'query': query,
        'semaine_actuelle': semaine_affichee,
        'date_debut': periode_debut,
        'date_fin': periode_fin,
        'periode_affichee': periode_affichee,
        'dimanche_isole': dimanche_date,  # utile pour le template si besoin
    })

# ----------------------------
# 📅 Plan de la semaine prochaine
# ----------------------------
@login_required
def plan_semaine_prochaine(request):
    today = date.today()
    start_next_week, end_next_week = get_week_bounds(today, "prochaine")
    semaine_prochaine = start_next_week.isocalendar()[1]

    employes = Employe.objects.filter(chef=request.user)

    for e in employes:
        # Demande qui couvre toute la semaine prochaine
        e.shift_semaine_prochaine = ShiftRequest.objects.filter(
            employe=e,
            chef=request.user,
            date_debut__lte=start_next_week,
            date_fin__gte=end_next_week
        ).order_by(STATUS_ORDER, '-created_at').first()

        # Dimanche de la semaine prochaine
        e.shift_dimanche_semaine_prochaine = ShiftRequest.objects.filter(
            employe=e,
            chef=request.user,
            date_debut=end_next_week,
            date_fin=end_next_week
        ).order_by(STATUS_ORDER, '-created_at').first()

    return render(request, 'employes/plan_semaine_prochaine.html', {
        'employes': employes,
        'start_next_week': start_next_week,
        'end_next_week': end_next_week,
        'semaine_prochaine': semaine_prochaine,
    })


# ----------------------------
# ✏️ Modifier le shift d’un employé (semaine entière)
#     - respecte la semaine cible (courante/prochaine)
#     - n’applique jamais immédiatement sur l’employé (demande RH uniquement)
# ----------------------------
@login_required
def modifier_shift(request, employe_id):
    employe = get_object_or_404(Employe, id=employe_id, chef=request.user)

    if request.method == 'GET':
        # Déduire et mémoriser la semaine cible pour le POST si le template n’envoie pas le hidden input
        semaine_cible = resolve_semaine_cible(request, default='courante')
        request.session['semaine_cible_modifier_shift'] = semaine_cible
    else:
        # Récupérer depuis POST ou session
        semaine_cible = request.POST.get('semaine') or request.session.get('semaine_cible_modifier_shift', 'courante')

    start_week, end_week = get_week_bounds(date.today(), semaine_cible)

    if request.method == 'POST':
        form = ShiftForm(request.POST, instance=employe)
        if form.is_valid():
            ancien_shift = employe.shift
            nouveau_shift = form.cleaned_data['shift']

            if ancien_shift != nouveau_shift:
                # Créer la demande (EN_ATTENTE) pour la semaine ciblée
                ShiftRequest.objects.create(
                    employe=employe,
                    chef=request.user,
                    ancien_shift=ancien_shift,
                    nouveau_shift=nouveau_shift,
                    statut="EN_ATTENTE",
                    date_debut=start_week,
                    date_fin=end_week,
                    is_next_week=(semaine_cible == 'prochaine')
                )

                # Email RH
                subject = f"Nouvelle demande de shift ({'semaine prochaine' if semaine_cible == 'prochaine' else 'semaine courante'}) pour {employe.nom} {employe.prenom}"
                message = (
                    f"Le chef {request.user.username} a modifié le shift (semaine) de {employe.nom} {employe.prenom}.\n\n"
                    f"Ancien shift : {ancien_shift}\n"
                    f"Nouveau shift : {nouveau_shift}\n"
                    f"Du {start_week.strftime('%d-%m-%Y')} au {end_week.strftime('%d-%m-%Y')}\n\n"
                    f"Veuillez accepter ou refuser cette demande dans le système RH."
                )
                send_mail(subject, message, settings.DEFAULT_FROM_EMAIL, settings.RH_EMAILS, fail_silently=True)


            # Nettoyage de la session et redirection
            request.session.pop('semaine_cible_modifier_shift', None)
            return redirect('plan_semaine_prochaine' if semaine_cible == 'prochaine' else 'liste_employes')
    else:
        form = ShiftForm(instance=employe)

    return render(request, 'employes/modifier_shift.html', {
        'form': form,
        'employe': employe,
        'semaine_cible': semaine_cible,
        'date_debut': start_week,
        'date_fin': end_week,
    })


# ----------------------------
# 🧠 Modifier shifts en masse (courant ou prochain)
#     - applique immédiatement sur Employe.shift uniquement pour la semaine courante
#     - déduit "prochaine" si le referer est la page de plan_semaine_prochaine
# ----------------------------
@login_required
def modifier_shift_multiple(request):
    if request.method != "POST":
        messages.error(request, "Méthode non autorisée.")
        return redirect('liste_employes')

    employes_ids = request.POST.getlist("employes_ids")
    nouveau_shift = request.POST.get("shift")
    semaine_cible = resolve_semaine_cible(request, default="courante")

    date_debut_str = request.POST.get("date_debut")
    date_fin_str = request.POST.get("date_fin")

    # Vérification des champs obligatoires
    if not (employes_ids and nouveau_shift):
        messages.error(request, "Veuillez sélectionner des employés et un shift.")
        return redirect('plan_semaine_prochaine' if semaine_cible == 'prochaine' else 'liste_employes')

    # Calcul des dates
    if date_debut_str and date_fin_str:
        date_debut = parse_date_safe(date_debut_str)
        date_fin = parse_date_safe(date_fin_str)
        if not date_debut or not date_fin:
            messages.error(request, "Dates invalides.")
            return redirect('plan_semaine_prochaine' if semaine_cible == 'prochaine' else 'liste_employes')
        # Déterminer si c'est la semaine prochaine (au cas où on a envoyé des dates manuelles)
        is_next_week = (semaine_cible == "prochaine") or (date_debut >= get_week_bounds(date.today(), "prochaine")[0])
    else:
        date_debut, date_fin = get_week_bounds(date.today(), semaine_cible)
        is_next_week = (semaine_cible == "prochaine")

    message_lines = []

    for emp_id in employes_ids:
        employe = get_object_or_404(Employe, id=emp_id, chef=request.user)
        ancien_shift = employe.shift

        # Création d'une nouvelle ShiftRequest
        ShiftRequest.objects.create(
            employe=employe,
            chef=request.user,
            ancien_shift=ancien_shift,
            nouveau_shift=nouveau_shift,
            statut="EN_ATTENTE",
            date_debut=date_debut,
            date_fin=date_fin,
            is_next_week=is_next_week
        )

        # Appliquer immédiatement uniquement pour la semaine courante
        if not is_next_week:
            employe.shift = nouveau_shift
            employe.save(update_fields=['shift'])

        message_lines.append(
            f"- {employe.nom} {employe.prenom} : {ancien_shift} ➝ {nouveau_shift} "
            f"({date_debut.strftime('%d-%m-%Y')} → {date_fin.strftime('%d-%m-%Y')})"
        )

    # Mail RH unique
    subject = f"Nouvelle demande de shift pour {len(employes_ids)} employé(s)"
    message = f"Chef {request.user.username} a soumis les modifications suivantes :\n\n" + "\n".join(message_lines)
    send_mail(subject, message, settings.DEFAULT_FROM_EMAIL, settings.RH_EMAILS, fail_silently=True)


    messages.success(request, f"Demandes envoyées au RH ({'semaine prochaine' if is_next_week else 'semaine courante'}).")
    return redirect('plan_semaine_prochaine' if is_next_week else 'liste_employes')


# ----------------------------
# 🔎 Rechercher un employé (hors équipe du chef)
# ----------------------------
@login_required
def rechercher_employe(request):
    query = request.GET.get('q', '')
    employes = Employe.objects.exclude(chef=request.user)

    if query:
        employes = employes.filter(
            Q(matricule__iexact=query) |
            Q(nom__icontains=query) |
            Q(prenom__icontains=query)
        )

    # Annoter chaque employé avec "demande_envoyee"
    demandes_subquery = Demande.objects.filter(
        employe=OuterRef('pk'),
        demandeur=request.user,
        statut="EN_ATTENTE"
    )
    employes = employes.annotate(
        demande_envoyee=Exists(demandes_subquery)
    )

    return render(request, 'employes/rechercher.html', {
        'employes': employes,
        'query': query
    })


# ----------------------------
# 👨‍✈️ Liste des chefs et leurs employés (semaine courante)
# ----------------------------
@login_required
def liste_chefs(request):
    """
    Vue RH : affiche UNIQUEMENT les employés pour lesquels un chef a créé
    une ShiftRequest pour la semaine courante (hors dimanche).
    Si un employé n'a PAS été coché par son chef, il N'APPARAÎT PAS.
    """
    today = date.today()
    start_semaine = today - timedelta(days=today.weekday())
    end_semaine = start_semaine + timedelta(days=6)
    dimanche_date = end_semaine

    # === Récupérer UNIQUEMENT les ShiftRequest existantes pour la semaine courante (hors dimanche) ===
    demandes_qs = ShiftRequest.objects.filter(
        date_debut__lte=end_semaine,
        date_fin__gte=start_semaine
    ).exclude(
        # Exclure les demandes qui concernent uniquement le dimanche
        date_debut=dimanche_date,
        date_fin=dimanche_date
    ).select_related('employe', 'chef').order_by('chef__username', 'employe__nom', '-created_at')

    # Dédupliquer: garder la demande la plus récente par (chef, employe)
    latest_by_pair = {}
    for req in demandes_qs:
        key = (req.chef_id, req.employe_id)
        if key not in latest_by_pair or req.created_at > latest_by_pair[key].created_at:
            latest_by_pair[key] = req

    # Organiser par chef - SEULS les employés avec une ShiftRequest apparaissent
    par_chef = {}
    for req in latest_by_pair.values():
        e = req.employe
        e.shiftrequest_courante = req
        par_chef.setdefault(req.chef, []).append(e)

    data = [{"chef": chef, "employes": emp_list} for chef, emp_list in par_chef.items()]

    return render(request, "employes/liste_chefs.html", {
        "chefs_data": data,
        "start_semaine": start_semaine,
        "end_semaine": end_semaine,
        "dimanche_isole": dimanche_date,
        "has_selection": bool(data),
    })


# ----------------------------
# 👨‍✈️ Liste des chefs (semaine prochaine)
# ----------------------------
@login_required
def liste_chefs_semaine_prochaine(request):
    today = datetime.today().date()
    start_next_week = today + timedelta(days=(7 - today.weekday()))
    end_next_week = start_next_week + timedelta(days=6)
    semaine_prochaine = start_next_week.isocalendar()[1]

    demandes_qs = ShiftRequest.objects.filter(
        date_debut__lte=end_next_week,
        date_fin__gte=start_next_week
    ).select_related('employe', 'chef').order_by('chef__username', 'employe__nom', '-created_at')

    latest_by_pair = {}
    for req in demandes_qs:
        key = (req.chef_id, req.employe_id)
        if key not in latest_by_pair or req.created_at > latest_by_pair[key].created_at:
            latest_by_pair[key] = req

    par_chef = {}
    for req in latest_by_pair.values():
        e = req.employe
        e.shift_semaine_prochaine = req
        par_chef.setdefault(req.chef, []).append(e)

    data = [{"chef": chef, "employes": emp_list} for chef, emp_list in par_chef.items()]

    return render(request, 'employes/plan_chefs_semaine_prochaine.html', {
        'chefs_data': data,
        'start_next_week': start_next_week,
        'end_next_week': end_next_week,
        'semaine_prochaine': semaine_prochaine,
        'has_selection': bool(data),
    })


# ----------------------------
# 🗓️ Plan du dimanche (côté RH) — lit la base (plus de session)
# ----------------------------
@login_required
def plan_dimanche_rh(request):
    """
    Vue RH : affiche uniquement les employés pour lesquels il existe
    une ShiftRequest ciblant le dimanche courant (tous statuts).
    - Déduplication : on garde la ShiftRequest la plus récente par (chef, employe).
    - Vérification : on s'assure que req.chef == employe.chef (évite les incohérences).
    - Optionnel (commenté) : ne garder que les demandes créées pendant la semaine courante.
    """
    # === 1) calcul du dimanche courant ===
    today = date.today()
    start_week = today - timedelta(days=today.weekday())  # lundi
    end_week = start_week + timedelta(days=6)             # dimanche
    sunday = end_week

    # === 2) récupérer toutes les ShiftRequest ciblant ce dimanche (tous statuts) ===
    demandes_qs = (
        ShiftRequest.objects
        .filter(date_debut=sunday, date_fin=sunday, statut__in=["EN_ATTENTE", "ACCEPTE", "REFUSE"])
        .select_related('employe', 'chef')
        .order_by('chef__username', 'employe__nom', '-created_at')
    )

    # === 3) OPTIONNEL : si tu veux ignorer d'anciennes demandes pour la même date,
    # décommente la ligne suivante pour ne garder que les demandes créées pendant la semaine courante ===
    # demandes_qs = demandes_qs.filter(created_at__date__gte=start_week, created_at__date__lte=end_week)

    # === 4) Déduplication : garder la demande la plus récente par (chef, employe) ===
    # On utilisera un dict pour garder la ShiftRequest la plus récente pour chaque clé.
    latest_by_pair = {}
    for req in demandes_qs:
        key = (req.chef_id, req.employe_id)
        # si la clé n'existe pas ou si cette req est plus récente, la remplacer
        existing = latest_by_pair.get(key)
        if existing is None or req.created_at > existing.created_at:
            latest_by_pair[key] = req

    # === 5) Filtrage défensif : s'assurer que la ShiftRequest correspond bien à l'employé (chef cohérent) ===
    par_chef = {}
    debug_list = []  # pour aider au diagnostic
    for (chef_id, emp_id), req in latest_by_pair.items():
        e = req.employe

        # Vérifie que l'employé a bien le chef référencé par la request
        # (si ton modèle Employe a un champ 'chef', sinon supprime cette vérif)
        try:
            # si Employe.chef existe, vérifier
            if hasattr(e, 'chef') and e.chef_id and e.chef_id != req.chef_id:
                # incohérence détectée : ignorer cette ligne (ou la journaliser)
                debug_list.append({
                    "reason": "chef_mismatch",
                    "req_id": req.id,
                    "req_chef_id": req.chef_id,
                    "employe_chef_id": getattr(e, 'chef_id', None),
                    "employe_id": e.id,
                    "employe_nom": f"{e.nom} {e.prenom}",
                })
                continue
        except Exception:
            # si une erreur survient lors de la vérif, on la conserve mais on logge
            debug_list.append({
                "reason": "verif_exception",
                "req_id": req.id,
                "employe_id": getattr(e, 'id', None),
            })

        # Enrichir l'objet employé avec les infos utiles pour le template
        e.shift_dimanche = req.nouveau_shift
        e.travaille_dimanche = True
        e.statut_dimanche = req.statut
        e.request_id = req.id
        e.request_created_at = req.created_at

        par_chef.setdefault(req.chef, []).append(e)

        # Debug utile pour suivre chaque request incluse
        debug_list.append({
            "reason": "included",
            "req_id": req.id,
            "chef_id": req.chef_id,
            "employe_id": e.id,
            "statut": req.statut,
            "created_at": req.created_at,
        })

    # === 6) Préparer la structure pour le template ===
    data = [{"chef": chef, "employes": emp_list} for chef, emp_list in par_chef.items()]

    # === 7) Statistiques / debug pour t'aider à voir d'où viennent les lignes ===
    debug_summary = {
        "total_requests_for_sunday": demandes_qs.count(),
        "distinct_pairs_after_latest_filter": len(latest_by_pair),
        "included_pairs": sum(len(v) for v in par_chef.values()),
        "debug_entries_sample": debug_list[:50],  # limite affichée pour éviter surcharge
    }

    return render(request, 'employes/plan_dimanche_rh.html', {
        "chefs_data": data,
        "start_week": start_week,
        "end_week": end_week,
        "has_selection": bool(data),
        "debug_summary": debug_summary,   # tu peux afficher ça conditionnellement dans le template
    })

# ----------------------------
# 📤 Export Excel — Employés
# ----------------------------
@login_required
def export_employes_excel(request):
    import openpyxl
    from django.utils.dateparse import parse_date
    from datetime import date
    from django.http import HttpResponse

    # 1️⃣ Lecture des dates depuis les paramètres GET
    date_debut_str = request.GET.get('date_debut')
    date_fin_str = request.GET.get('date_fin')
    periode_debut = parse_date(date_debut_str) if date_debut_str else None
    periode_fin = parse_date(date_fin_str) if date_fin_str else None

    # 2️⃣ Fallback sur semaine courante (comme dans liste_employes)
    if not (periode_debut and periode_fin):
        periode_debut, periode_fin = get_week_bounds(date.today(), "courante")

    # 3️⃣ Création du fichier Excel
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Employés"

    headers = ["Matricule", "Nom", "Prénom", "Station", "Chef", "Shift", "Date Début", "Date Fin"]
    ws.append(headers)

    employes = Employe.objects.filter(chef=request.user)

    # 4️⃣ Pour chaque employé, récupérer le même shift que dans la liste
    for e in employes:
        shift = ShiftRequest.objects.filter(
            employe=e,
            chef=request.user,
            date_debut__lte=periode_fin,
            date_fin__gte=periode_debut
        ).exclude(
            date_debut=get_sunday_of_week(periode_debut),
            date_fin=get_sunday_of_week(periode_debut)
        ).order_by(STATUS_ORDER, '-created_at').first()

        date_debut = shift.date_debut.strftime("%d-%m-%Y") if shift and shift.date_debut else ""
        date_fin = shift.date_fin.strftime("%d-%m-%Y") if shift and shift.date_fin else ""

        ws.append([
            e.matricule,
            e.nom,
            e.prenom,
            str(e.station) if e.station else "",
            e.chef.username if e.chef else "",
            e.shift if e.shift else "",
            date_debut,
            date_fin
        ])

    # 5️⃣ Réponse HTTP
    response = HttpResponse(
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    response["Content-Disposition"] = 'attachment; filename="employes.xlsx"'
    wb.save(response)
    return response



# ----------------------------
# 📤 Export Excel — Chefs + Employés
# ----------------------------
@login_required
def export_chefs_excel(request):
    import openpyxl
    from django.utils.dateparse import parse_date
    from datetime import date

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Chefs et Employés"

    headers = ["Matricule", "Nom", "Prénom", "Station", "Chef", "Shift", "Date Début", "Date Fin"]
    ws.append(headers)

    # 1️⃣ Lecture des dates depuis les paramètres GET
    date_debut_str = request.GET.get('date_debut')
    date_fin_str = request.GET.get('date_fin')
    periode_debut = parse_date(date_debut_str) if date_debut_str else None
    periode_fin = parse_date(date_fin_str) if date_fin_str else None

    # 2️⃣ Fallback sur semaine courante
    if not (periode_debut and periode_fin):
        periode_debut, periode_fin = get_week_bounds(date.today(), "courante")

    chefs = User.objects.filter(employes__isnull=False).distinct()
    
    for chef in chefs:
        employes = Employe.objects.filter(chef=chef)
        for e in employes:
            # 3️⃣ Filtrer par période
            shift_request = ShiftRequest.objects.filter(
                employe=e,
                date_debut__lte=periode_fin,
                date_fin__gte=periode_debut
            ).exclude(
                date_debut=get_sunday_of_week(periode_debut),
                date_fin=get_sunday_of_week(periode_debut)
            ).order_by(STATUS_ORDER, '-created_at').first()

            # Dates du shift request
            date_debut = shift_request.date_debut.strftime("%d-%m-%Y") if shift_request and shift_request.date_debut else ""
            date_fin = shift_request.date_fin.strftime("%d-%m-%Y") if shift_request and shift_request.date_fin else ""

            # 4️⃣ Utiliser le shift de l'employé (pas du ShiftRequest)
            ws.append([
                e.matricule,
                e.nom,
                e.prenom,
                str(e.station) if e.station else "",
                e.chef.username if e.chef else "",
                e.shift if e.shift else "",  # ✅ Shift de l'employé
                date_debut,
                date_fin
            ])

    response = HttpResponse(
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    response["Content-Disposition"] = 'attachment; filename="chefs_employes.xlsx"'
    wb.save(response)
    return response


# ----------------------------
# 📤 Export Excel — Chefs (Semaine prochaine)
# ----------------------------
@login_required
def export_chefs_semaine_prochaine_excel(request):
    import openpyxl

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Chefs_Sem_Proch"

    headers = ["Matricule", "Nom", "Prénom", "Station", "Chef", "Shift Semaine Prochaine"]
    ws.append(headers)

    today = datetime.today().date()
    start_next_week = today + timedelta(days=(7 - today.weekday()))
    end_next_week = start_next_week + timedelta(days=6)

    # ✅ Même logique que liste_chefs_semaine_prochaine
    demandes_qs = ShiftRequest.objects.filter(
        date_debut__lte=end_next_week,
        date_fin__gte=start_next_week
    ).select_related('employe', 'chef').order_by('chef__username', 'employe__nom', '-created_at')

    # ✅ Garder uniquement la dernière demande par paire (chef, employe)
    latest_by_pair = {}
    for req in demandes_qs:
        key = (req.chef_id, req.employe_id)
        if key not in latest_by_pair or req.created_at > latest_by_pair[key].created_at:
            latest_by_pair[key] = req

    # ✅ Exporter UNIQUEMENT les employés qui ont une demande de shift
    for req in sorted(latest_by_pair.values(), key=lambda r: (r.chef.username, r.employe.nom)):
        e = req.employe
        chef = req.chef
        shift_val = req.nouveau_shift

        ws.append([
            str(e.matricule),
            str(e.nom),
            str(e.prenom),
            str(e.station) if e.station else "",
            str(chef.username),
            str(shift_val)
        ])

    # Ajustement largeur colonnes
    for col in ws.columns:
        max_length = 0
        column = col[0].column_letter
        for cell in col:
            try:
                if cell.value:
                    max_length = max(max_length, len(str(cell.value)))
            except:
                pass
        adjusted_width = (max_length + 2)
        ws.column_dimensions[column].width = adjusted_width

    response = HttpResponse(
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    response["Content-Disposition"] = 'attachment; filename="chefs_semaine_prochaine.xlsx"'
    wb.save(response)
    return response


# ----------------------------
# 📤 Export Excel — Plan Dimanche RH (depuis la base)
# ----------------------------
@login_required
def export_plan_dimanche_rh_excel(request):
    """
    Export Excel du plan de dimanche pour le RH,
    lit les ShiftRequest du dimanche (semaine courante).
    """
    import openpyxl

    today = date.today()
    start_week = today - timedelta(days=today.weekday())
    end_week = start_week + timedelta(days=6)
    sunday = end_week

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Plan Dimanche RH"

    headers = ["Matricule", "Nom", "Prénom", "Station", "Chef", "Shift dimanche"]
    ws.append(headers)

    demandes = ShiftRequest.objects.filter(
        date_debut=sunday, date_fin=sunday
    ).select_related('employe', 'chef').order_by(STATUS_ORDER, 'chef__username', 'employe__nom')

    for req in demandes:
        e = req.employe
        ws.append([
            e.matricule,
            e.nom,
            e.prenom,
            str(e.station) if e.station else "",
            req.chef.username if req.chef else "",
            req.nouveau_shift,
            
        ])

    response = HttpResponse(
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    response["Content-Disposition"] = 'attachment; filename="plan_dimanche_rh.xlsx"'
    wb.save(response)
    return response

@login_required
def export_shift_requests_excel(request):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Demandes_Shifts"

    # Entêtes
    headers = ["Employé", "Chef", "Ancien Shift", "Nouveau Shift", "Date Début", "Date Fin", "Créée le", "Période"]
    ws.append(headers)

    # Récupérer toutes les demandes
    demandes = ShiftRequest.objects.all().order_by(STATUS_ORDER, "-created_at")

    for d in demandes:
        # Détermination de la période
        periode = "Semaine en cours"
        if d.is_next_week:
            periode = "Semaine prochaine"
        elif d.date_debut and d.date_fin and d.date_debut == d.date_fin and d.date_debut.weekday() == 6:  # dimanche
            periode = "Dimanche"

        ws.append([
            str(d.employe),
            str(d.chef),
            str(d.ancien_shift),
            str(d.nouveau_shift),
            
            d.date_debut.strftime("%d/%m/%Y") if d.date_debut else "",
            d.date_fin.strftime("%d/%m/%Y") if d.date_fin else "",
            d.created_at.strftime("%d/%m/%Y %H:%M"),
            periode
        ])

    # Ajustement largeur colonnes
    for col in ws.columns:
        max_length = 0
        column = col[0].column_letter
        for cell in col:
            if cell.value:
                max_length = max(max_length, len(str(cell.value)))
        ws.column_dimensions[column].width = max_length + 2

    # Réponse HTTP pour téléchargement
    response = HttpResponse(
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    response["Content-Disposition"] = 'attachment; filename="demandes_shifts.xlsx"'
    wb.save(response)
    return response
# ----------------------------
# 🚨 Problèmes RH
# ----------------------------
@login_required
def liste_problemes_rh(request):
    problemes = ProblemeRH.objects.all().order_by("-date_signalement")
    return render(request, "employes/liste_problemes_rh.html", {"problemes": problemes})

@login_required
def export_problemes_excel(request):
    import openpyxl
    from django.http import HttpResponse
    from .models import ProblemeRH

    # Créer le classeur Excel
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Problèmes RH"

    # Ajouter l'en-tête
    ws.append(["Chef", "Message", "Date de signalement"])

    # Récupérer les problèmes
    problemes = ProblemeRH.objects.all().order_by("-date_signalement")
    for p in problemes:
        # Nom complet employé
        employe_nom = f"{p.employe.nom} {p.employe.prenom}" if p.employe else "—"
        # Nom complet chef (username si first_name/last_name vides)
        if p.chef:
            chef_nom = p.chef.get_full_name() or p.chef.username
        else:
            chef_nom = "—"

        # Ajouter la ligne dans Excel
        ws.append([
            
            
            chef_nom,
            p.message,
            p.date_signalement.strftime("%d/%m/%Y %H:%M"),
           
        ])

    # Préparer la réponse HTTP pour téléchargement
    response = HttpResponse(
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    response['Content-Disposition'] = 'attachment; filename=problemes_rh.xlsx'

    wb.save(response)
    return response



@login_required
def signaler_probleme_rh(request):
    if request.method == "POST":
        message = request.POST.get("message")

        probleme = ProblemeRH.objects.create(
            chef=request.user,
            message=message
        )

        send_mail(
    subject=f"[ALERTE RH] Nouveau problème signalé par {request.user.username}",
    message=f"""
Chef d'équipe : {request.user.username}

Message :
{message}

Date : {probleme.date_signalement.strftime('%d-%m-%Y %H:%M')}
""",
    from_email=settings.DEFAULT_FROM_EMAIL,
    recipient_list=settings.RH_EMAILS,
    fail_silently=True,
)


        messages.success(request, "Votre problème a été signalé au service RH.")
        return redirect("liste_employes")
    return redirect("liste_employes")


def choix_chefs(request):
    return render(request, 'employes/choix_chefs.html')


# ----------------------------
# 📋 Liste et actions sur les demandes de shift
# ----------------------------
@login_required
def liste_shift_requests(request):
    # ✅ UNE requête avec toutes les relations
    demandes = ShiftRequest.objects.select_related(
        'employe', 
        'employe__station',
        'chef'
    ).order_by(STATUS_ORDER, "-created_at")

    today = date.today()
    if today.weekday() == 6:  # dimanche
        start_next_week = today + timedelta(days=(7 - today.weekday()))
        end_next_week = start_next_week + timedelta(days=6)

        # ✅ UNE requête avec select_related
        next_week_requests = ShiftRequest.objects.filter(
            is_next_week=True,
            statut="ACCEPTE",
            date_debut__lte=start_next_week,
            date_fin__gte=end_next_week
        ).select_related('employe')

        # ✅ Bulk update au lieu de boucle
        if next_week_requests.exists():
            # Collecter les mises à jour
            employe_updates = []
            request_ids = []

            for req in next_week_requests:
                req.employe.shift = req.nouveau_shift
                employe_updates.append(req.employe)
                request_ids.append(req.id)

            # ✅ UNE requête pour tous les employés
            Employe.objects.bulk_update(employe_updates, ['shift'])

            # ✅ UNE requête pour toutes les requests
            ShiftRequest.objects.filter(id__in=request_ids).update(is_next_week=False)

    return render(request, "employes/liste_shift_requests.html", {"demandes": demandes})


@login_required
@require_POST
def action_shift_requests(request):
    ids = request.POST.getlist('selected')
    action = request.POST.get('action')

    if not ids:
        messages.warning(request, "Veuillez sélectionner au moins une demande.")
        return redirect('liste_shift_requests')

    qs = ShiftRequest.objects.filter(id__in=ids)

    if action == 'accepter':
        count = qs.filter(statut="EN_ATTENTE").update(statut="ACCEPTE")
        messages.success(request, f"{count} demande(s) acceptée(s).")
    elif action == 'refuser':
        count = qs.filter(statut="EN_ATTENTE").update(statut="REFUSE")
        messages.success(request, f"{count} demande(s) refusée(s).")
    elif action == 'supprimer':
        count = qs.count()
        qs.delete()
        messages.success(request, f"{count} demande(s) supprimée(s).")
    else:
        messages.error(request, "Action inconnue.")

    return redirect('liste_shift_requests')


# ----------------------------
# 💬 Commentaires employé
# ----------------------------
@login_required
def ajouter_commentaire(request, employe_id):
    employe = get_object_or_404(Employe, id=employe_id)
    
    # Permissions
    is_chef = employe.chef == request.user
    is_admin = request.user.is_superuser or request.user.is_staff
    
    if not (is_chef or is_admin):
        messages.error(request, "Non autorisé.")
        return redirect('liste_employes')

    if request.method == 'POST':
        form = CommentaireEmployeForm(request.POST)
        if form.is_valid():
            commentaire = form.save(commit=False)
            commentaire.employe = employe
            commentaire.auteur = request.user
            commentaire.save()
            messages.success(request, "Commentaire ajouté !")
            
            # ✅ Retourner à la page précédente
            referer = request.META.get('HTTP_REFERER')
            if referer:
                return redirect(referer)
            return redirect('liste_employes')
    else:
        form = CommentaireEmployeForm()

    commentaires = employe.commentaires.all().order_by('-date_creation')
    
    return render(request, 'employes/ajouter_commentaire.html', {
        'form': form,
        'employe': employe,
        'commentaires': commentaires,
    })


@login_required
def supprimer_commentaire(request, commentaire_id):
    commentaire = get_object_or_404(CommentaireEmploye, id=commentaire_id)
    employe = commentaire.employe
    
    # L'auteur peut supprimer son propre commentaire
    # Le chef de l'employé peut supprimer les commentaires sur ses employés
    # Le superuser/staff peut tout supprimer
    is_auteur = request.user == commentaire.auteur
    is_chef = employe.chef == request.user
    is_admin = request.user.is_superuser or request.user.is_staff

    if is_auteur or is_chef or is_admin:
        commentaire.delete()
        messages.success(request, "Commentaire supprimé avec succès !")
    else:
        messages.error(request, "Vous n'êtes pas autorisé à supprimer ce commentaire.")

    # Rediriger vers la page précédente ou la page de commentaires
    next_url = request.GET.get('next')
    if next_url:
        return redirect(next_url)
    return redirect('ajouter_commentaire', employe_id=employe.id)


# ----------------------------
# 👥 Gestion employés (admin)
# ----------------------------
def ajouter_employe(request):
    if request.method == "POST":
        form = EmployeForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('admin_gestion_employes')
    else:
        form = EmployeForm()
    return render(request, 'employes/ajouter_modifier_employe.html', {'form': form, 'titre': 'Ajouter un employé'})


def modifier_employe(request, employe_id):
    employe = get_object_or_404(Employe, id=employe_id)
    if request.method == "POST":
        form = EmployeForm(request.POST, instance=employe)
        if form.is_valid():
            form.save()
            return redirect('admin_gestion_employes')
    else:
        form = EmployeForm(instance=employe)
    return render(request, 'employes/ajouter_modifier_employe.html', {'form': form, 'titre': 'Modifier un employé'})


def supprimer_employe(request, employe_id):
    employe = get_object_or_404(Employe, id=employe_id)
    employe.delete()
    return redirect('admin_gestion_employes')


# Variante CSRF-exempt si tu en as besoin ailleurs (garde une seule des deux versions d'ajouter_employe)
@csrf_exempt
def ajouter_employe(request):
    if request.method == "POST":
        form = EmployeForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('admin_gestion_employes')
    else:
        form = EmployeForm()
    return render(request, 'employes/ajouter_employe.html', {'form': form, 'titre': 'Ajouter un Employé'})


@login_required
def admin_gestion_employes(request):
    query = request.GET.get('q')
    employes = Employe.objects.all().select_related('chef', 'station')

    if query:
        employes = employes.filter(
            Q(matricule__icontains=query) |
            Q(nom__icontains=query) |
            Q(prenom__icontains=query)
        )

    today = date.today()
    start_semaine = today - timedelta(days=today.weekday())  # lundi
    end_semaine = start_semaine + timedelta(days=6)          # dimanche
    dimanche_date = end_semaine  # isoler le dimanche

    for e in employes:
        # Semaine complète hors dimanche
        shift_request = ShiftRequest.objects.filter(
            employe=e,
            date_debut__lte=end_semaine,
            date_fin__gte=start_semaine
        ).exclude(
            date_debut=dimanche_date,
            date_fin=dimanche_date
        ).order_by(STATUS_ORDER, '-created_at').first()
        e.shiftrequest_courante = shift_request

        # Dimanche isolé
        shift_request_dimanche = ShiftRequest.objects.filter(
            employe=e,
            date_debut=dimanche_date,
            date_fin=dimanche_date
        ).order_by(STATUS_ORDER, '-created_at').first()
        e.shiftrequest_dimanche = shift_request_dimanche

    return render(request, "employes/admin_gestion_employes.html", {
        "employes": employes,
        "query": query,
        "start_semaine": start_semaine,
        "end_semaine": end_semaine,
        "dimanche_isole": dimanche_date
    })


# ----------------------------
# 🗓️ Plan du dimanche (Chef) — crée des ShiftRequest EN_ATTENTE
# ----------------------------
@login_required
def plan_demanche(request):
    today = date.today()
    start_week = today - timedelta(days=today.weekday())
    end_week = start_week + timedelta(days=6)

    chef = request.user
    employes = Employe.objects.filter(chef=chef).select_related('station')
    total_employes = employes.count()

    # Récupération UX locale depuis la session
    dimanche_selection = request.session.get('dimanche_selection', [])
    dimanche_shifts = request.session.get('dimanche_shifts', {})

    # Reset si demandé
    if "reset" in request.GET:
        request.session.pop('dimanche_selection', None)
        request.session.pop('dimanche_shifts', None)
        messages.info(request, "Affichage réinitialisé.")
        return redirect('plan_demanche')

    # Choices pour le select des shifts
    shift_choices = Employe._meta.get_field('shift').choices
    sunday_for_status = end_week  # dimanche de la semaine courante

    # Préparer les attributs pour le template
    for e in employes:
        req_dim = ShiftRequest.objects.filter(
            employe=e,
            chef=chef,
            date_debut=sunday_for_status,
            date_fin=sunday_for_status
        ).order_by('-created_at').first()

        e.statut_dimanche = req_dim.statut if req_dim else None
        e.shift_dimanche = dimanche_shifts.get(str(e.id), req_dim.nouveau_shift if req_dim else e.shift)
        e.travaille_dimanche = str(e.id) in dimanche_selection or bool(req_dim)

    data = [{"chef": chef, "employes": employes}]

    if request.method == "POST":
        dimanche_ids = request.POST.getlist("dimanche_ids")
        dimanche_shifts_new = {}
        for eid in dimanche_ids:
            shift_value = request.POST.get(f"shift_dimanche_{eid}", "")
            dimanche_shifts_new[eid] = shift_value

        # Stocker UX
        request.session['dimanche_selection'] = dimanche_ids
        request.session['dimanche_shifts'] = dimanche_shifts_new

        # Déterminer le dimanche cible
        semaine_cible = request.POST.get("semaine", "courante")
        base_monday = start_week if semaine_cible == "courante" else (start_week + timedelta(days=7))
        sunday_date = base_monday + timedelta(days=6)

        # --- 1) Nettoyer les doublons pour chaque employé sélectionné ---
        for e in employes:
            duplicates = ShiftRequest.objects.filter(
                chef=chef,
                employe=e,
                date_debut=sunday_date,
                date_fin=sunday_date
            ).order_by('-created_at')
            if duplicates.count() > 1:
                for dup in duplicates[1:]:
                    dup.delete()

        # --- 2) Supprimer les demandes non sélectionnées ---
        ShiftRequest.objects.filter(
            chef=chef,
            date_debut=sunday_date,
            date_fin=sunday_date
        ).exclude(employe_id__in=dimanche_ids).delete()

        created, updated = 0, 0
        email_lines = []

        # --- 3) Créer ou mettre à jour les demandes sélectionnées ---
        for eid in dimanche_ids:
            e = get_object_or_404(Employe, id=eid, chef=chef)
            shift_value = dimanche_shifts_new.get(eid, e.shift)

            req, created_flag = ShiftRequest.objects.update_or_create(
                chef=chef,
                employe=e,
                date_debut=sunday_date,
                date_fin=sunday_date,
                defaults={
                    'ancien_shift': e.shift,
                    'nouveau_shift': shift_value,
                    'statut': 'EN_ATTENTE',
                    'is_next_week': (semaine_cible == "prochaine")
                }
            )
            if created_flag:
                created += 1
            else:
                updated += 1

            email_lines.append(
                f"- {e.nom} {e.prenom} : Dimanche {sunday_date.strftime('%d-%m-%Y')} → {shift_value} (ancien: {e.shift})"
            )

        # --- 4) Envoyer email au RH ---
        if email_lines:
            subject = f"Plan de dimanche ({'semaine prochaine' if semaine_cible=='prochaine' else 'semaine courante'}) - demandes EN ATTENTE"
            message = f"Chef: {request.user.username}\n\n" + "\n".join(email_lines) + "\n\nMerci de valider/refuser."
            send_mail(subject, message, settings.DEFAULT_FROM_EMAIL, settings.RH_EMAILS, fail_silently=False)


        messages.success(request, f"Plan de dimanche envoyé au RH ({created} créé(s), {updated} mis à jour).")
        return redirect('plan_demanche')

    # Filtrage visuel si sélection active
    if dimanche_selection:
        employes = [e for e in employes if str(e.id) in dimanche_selection]
        data = [{"chef": chef, "employes": employes}]

    return render(request, 'employes/plan_demanche.html', {
        "chefs_data": data,
        "start_week": start_week,
        "end_week": end_week,
        "has_selection": bool(dimanche_selection),
        "total_employes": total_employes,
        "shift_choices": shift_choices,
    })