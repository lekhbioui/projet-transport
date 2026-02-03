from django import forms
from .models import Employe
from .models import CommentaireEmploye

# forms.py
class EmployeForm(forms.ModelForm):
    class Meta:
        model = Employe
        fields = ['matricule', 'nom', 'prenom', 'station', 'shift', 'chef']



class ShiftForm(forms.ModelForm):
    class Meta:
        model = Employe
        fields = ['shift']
        widgets = {
            'shift': forms.Select(attrs={'class': 'form-select'}),  
        }






class CommentaireEmployeForm(forms.ModelForm):
    class Meta:
        model = CommentaireEmploye
        fields = ['commentaire']
        widgets = {
            'commentaire': forms.Textarea(attrs={
                'class': 'form-control',
                'placeholder': 'Ajouter un commentaire...',
                'rows': 4,
            }),
        }


