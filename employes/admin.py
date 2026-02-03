from django.contrib import admin
from django import forms
from .models import Employe, Station, ShiftRequest
from import_export.admin import ImportExportModelAdmin
from import_export import resources, fields
from import_export.widgets import ForeignKeyWidget
from django.contrib.auth import get_user_model
from .models import CommentaireEmploye

User = get_user_model()

# ----------------------------
# Form personnalisé pour taper la station librement
# ----------------------------
class EmployeAdminForm(forms.ModelForm):
    station_name = forms.CharField(max_length=200, required=True, label="Station")

    class Meta:
        model = Employe
        fields = ['matricule', 'nom', 'prenom', 'chef', 'shift']  

    def save(self, commit=True):
        station_name = self.cleaned_data.pop('station_name')
        station, created = Station.objects.get_or_create(nom=station_name)
        self.instance.station = station
        return super().save(commit=commit)

# ----------------------------
# Widget pour créer automatiquement les stations lors de l'import
# ----------------------------
class StationWidget(ForeignKeyWidget):
    def clean(self, value, row=None, *args, **kwargs):
        if not value:
            return None
        obj, created = self.model.objects.get_or_create(nom=value)
        return obj

# ----------------------------
# Resource pour l'import/export
# ----------------------------
class EmployeResource(resources.ModelResource):
    matricule = fields.Field(
    column_name='matricule',  # minuscule pour correspondre à l'Excel
    attribute='matricule'
    )
    nom = fields.Field(
        column_name='nom',
        attribute='nom'
    )
    prenom = fields.Field(
        column_name='prenom',
        attribute='prenom'
    )
    chef = fields.Field(
        column_name='chef',
        attribute='chef',
        widget=ForeignKeyWidget(User, 'username')
    )
    station = fields.Field(
        column_name='station',
        attribute='station',
        widget=StationWidget(Station, 'nom')
    )
    shift = fields.Field(
        column_name='shift',
        attribute='shift'
    )


    class Meta:
        model = Employe
        import_id_fields = ('matricule',)
        fields = ('matricule', 'nom', 'prenom', 'chef', 'station', 'shift')

# ----------------------------
# Admin Employe
# ----------------------------
@admin.register(Employe)
class EmployeAdmin(ImportExportModelAdmin):
    resource_class = EmployeResource
    form = EmployeAdminForm  # form pour taper la station librement
    list_display = ("matricule", "nom", "prenom", "station", "chef", "shift")
    list_filter = ("station", "shift", "chef")
    search_fields = ("matricule", "nom", "prenom")

# ----------------------------
# Station Admin
# ----------------------------
@admin.register(Station)
class StationAdmin(admin.ModelAdmin):
    list_display = ("nom",)
    search_fields = ("nom",)

# ----------------------------
# ShiftRequest Admin
# ----------------------------
@admin.register(ShiftRequest)
class ShiftRequestAdmin(admin.ModelAdmin):
    list_display = ("employe", "chef", "ancien_shift", "nouveau_shift", "statut", "created_at")
    list_filter = ("statut", "created_at")
    actions = ["accepter_shift", "refuser_shift"]

    @admin.action(description="Marquer les demandes sélectionnées comme Acceptées")
    def accepter_shift(self, request, queryset):
        for shift_request in queryset.filter(statut="EN_ATTENTE"):
            shift_request.statut = "ACCEPTE"
            shift_request.save()

            # Mettre à jour le shift de l'employé UNIQUEMENT si la demande est pour la semaine courante
            # ou si elle est pour la semaine prochaine et qu'elle a été acceptée (cela dépend de votre logique métier)
            # Pour l'exemple, nous allons appliquer le shift si c'est pour la semaine courante.
            # Si vous voulez que le shift de la semaine prochaine soit appliqué au début de cette semaine,
            # il faudrait un mécanisme différent (par exemple, une tâche planifiée).

            # Pour la démonstration, nous mettons à jour le shift de l'employé si la demande concerne
            # le shift *actuel* de l'employé ou un shift qui devrait s'appliquer immédiatement.
            # Si votre `is_next_week` est utilisé, vous pouvez ajuster la logique.
            # Ici, nous allons simplement mettre à jour le shift de l'employé à son nouveau_shift
            # s'il s'agit d'une demande acceptée.
            employe = shift_request.employe
            employe.shift = shift_request.nouveau_shift
            employe.save()

        self.message_user(request, "Les demandes sélectionnées ont été marquées comme acceptées et les shifts des employés mis à jour.")

    @admin.action(description="Marquer les demandes sélectionnées comme Refusées")
    def refuser_shift(self, request, queryset):
        queryset.filter(statut="EN_ATTENTE").update(statut="REFUSE")
        self.message_user(request, "Les demandes sélectionnées ont été marquées comme refusées.")

# *******************
admin.site.register(CommentaireEmploye)