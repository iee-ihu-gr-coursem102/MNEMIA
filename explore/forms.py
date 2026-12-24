from __future__ import annotations

from pathlib import Path

from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User
from django.core.files.uploadedfile import UploadedFile

from .models import Collection, Quiz, QuizQuestion, RoleApplication

FILE_SIGNATURES: dict[str, tuple[bytes, ...]] = {
    '.pdf': (b'%PDF-',),
    '.png': (b'\x89PNG\r\n\x1a\n',),
    '.jpg': (b'\xff\xd8\xff',),
    '.jpeg': (b'\xff\xd8\xff',),
}
MAX_DOCUMENT_BYTES: int = 5 * 1024 * 1024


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


class QuizAssignUserForm(forms.Form):
    username = forms.CharField(label='Username χρήστη', max_length=150)

    def clean_username(self) -> str:
        username = self.cleaned_data['username'].strip()
        if not User.objects.filter(username=username).exists():
            raise forms.ValidationError('Δεν βρέθηκε χρήστης με αυτό το username.')
        return username


class RoleApplicationForm(forms.ModelForm):
    class Meta:
        model = RoleApplication
        fields = ('requested_role', 'full_name', 'organization', 'explanation', 'document')
        labels = {
            'requested_role': 'Επιθυμητός ρόλος',
            'full_name': 'Ονοματεπώνυμο',
            'organization': 'Φορέας / οργανισμός (προαιρετικό)',
            'explanation': 'Αιτιολόγηση αίτησης',
            'document': 'Βεβαίωση ιδιότητας (PDF, JPG, PNG · έως 5 MB)',
        }
        widgets = {'explanation': forms.Textarea(attrs={'rows': 5})}

    def _validate_signature(self, document: UploadedFile, suffix: str) -> None:
        header = document.read(12)
        document.seek(0)
        if not any(header.startswith(sig) for sig in FILE_SIGNATURES[suffix]):
            raise forms.ValidationError(
                'Ο πραγματικός τύπος αρχείου δεν συμφωνεί με την επέκταση.'
            )

    def clean_document(self) -> UploadedFile:
        document: UploadedFile | None = self.cleaned_data.get('document')
        if not document:
            raise forms.ValidationError('Η βεβαίωση είναι υποχρεωτική.')
        if document.size > MAX_DOCUMENT_BYTES:
            raise forms.ValidationError('Το αρχείο πρέπει να είναι έως 5 MB.')
        suffix = Path(document.name).suffix.lower()
        if suffix not in FILE_SIGNATURES:
            raise forms.ValidationError('Επιτρέπονται μόνο PDF, JPG και PNG.')
        self._validate_signature(document, suffix)
        return document