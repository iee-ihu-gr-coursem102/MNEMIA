from __future__ import annotations

from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User

from .models import Collection


class RegisterForm(UserCreationForm):
    email = forms.EmailField(label='Email', required=True)
    first_name = forms.CharField(label='Όνομα', max_length=150, required=False)

    class Meta:
        model = User
        fields = ('username', 'email', 'first_name', 'password1', 'password2')
        labels = {'username': 'Όνομα χρήστη'}

    def clean_email(self) -> str:
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('Αυτό το email χρησιμοποιείται ήδη.')
        return email


class LoginForm(AuthenticationForm):
    username = forms.CharField(label='Όνομα χρήστη')
    password = forms.CharField(label='Κωδικός', widget=forms.PasswordInput)


class CollectionForm(forms.ModelForm):
    class Meta:
        model = Collection
        fields = ('title', 'description', 'kind', 'is_public')