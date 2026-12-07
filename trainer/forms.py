from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserChangeForm, UserCreationForm

from .models import User


class LoginForm(AuthenticationForm):
    username = forms.EmailField(label="Электронная почта", widget=forms.EmailInput(
        attrs={"autocomplete": "email", "autofocus": True}
    ))
    error_messages = {
        "invalid_login": "Неверный логин или пароль.",
        "inactive": "Эта учётная запись отключена.",
    }

    def clean_username(self):
        return self.cleaned_data["username"].lower()


class RegisterForm(UserCreationForm):
    class Meta:
        model = User
        fields = ["email"]

    def clean_email(self):
        return self.cleaned_data["email"].lower()


class AccountChangeForm(UserChangeForm):
    class Meta:
        model = User
        fields = "__all__"
