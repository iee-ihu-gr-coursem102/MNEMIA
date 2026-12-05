from __future__ import annotations
from typing import Any

from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User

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


class ProfilePrivacyForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ('first_name', 'last_name', 'email')
        labels = {'first_name': 'Όνομα', 'last_name': 'Επώνυμο', 'email': 'Email'}

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self.user: User | None = kwargs.get('instance')
        super().__init__(*args, **kwargs)
        self.fields['email'].required = True

    def clean_email(self) -> str:
        email = self.cleaned_data['email'].strip().lower()
        pk = self.user.pk if self.user else None
        if User.objects.filter(email__iexact=email).exclude(pk=pk).exists():
            raise forms.ValidationError('Το email χρησιμοποιείται ήδη.')
        return email
