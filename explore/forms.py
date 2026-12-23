from __future__ import annotations

from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User

from .models import Collection, Quiz, QuizQuestion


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


class QuizForm(forms.ModelForm):
    class Meta:
        model = Quiz
        fields = ('title', 'description', 'is_public')


class QuizQuestionForm(forms.ModelForm):
    class Meta:
        model = QuizQuestion
        fields = ('prompt', 'option_a', 'option_b', 'option_c', 'correct_answer', 'record_id')
        labels = {
            'prompt': 'Ερώτηση',
            'option_a': 'Επιλογή A',
            'option_b': 'Επιλογή B',
            'option_c': 'Επιλογή C',
            'correct_answer': 'Σωστή απάντηση',
            'record_id': 'Europeana record ID (προαιρετικό, π.χ. /123/abc για αυτόματη εικόνα)',
        }

    def clean_record_id(self) -> str:
        record_id = self.cleaned_data.get('record_id', '').strip()
        if record_id and not record_id.startswith('/'):
            raise forms.ValidationError('Το Europeana record ID πρέπει να ξεκινά με "/".')
        return record_id