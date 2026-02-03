from django.db import migrations

def transfer_adresses(apps, schema_editor):
    Employe = apps.get_model("employes", "Employe")
    Adresse = apps.get_model("employes", "Adresse")

    for employe in Employe.objects.all():
        if employe.adresse:  # ex: "TINGHIR"
            adresse_obj, created = Adresse.objects.get_or_create(nom=employe.adresse)
            employe.adresse = adresse_obj
            employe.save()

class Migration(migrations.Migration):

    dependencies = [
        ("employes", "0005_previous_migration"),  # adapte ici
    ]

    operations = [
        migrations.RunPython(transfer_adresses),
    ]
