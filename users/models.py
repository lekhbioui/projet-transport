from django.contrib.auth.models import AbstractUser
from django.db import models

class CustomUser(AbstractUser):
    ROLE_CHOICES = (
        
        ('CHEF', 'Chef d’équipe'),
        ('ADMIN', 'Admin'),
    )
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default='CHEF')

    

    def is_chef(self):
        return self.role == 'CHEF'
