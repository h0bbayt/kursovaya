from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django import forms

from .forms import AccountChangeForm, RegisterForm
from .models import Question, Ticket, Topic, User


@admin.register(User)
class AccountAdmin(UserAdmin):
    add_form = RegisterForm
    form = AccountChangeForm
    ordering = ["email"]
    list_display = ["email", "is_active", "is_staff", "date_joined"]
    search_fields = ["email"]
    fieldsets = [
        (None, {"fields": ["email", "password"]}),
        ("Доступ", {"fields": ["is_active", "is_staff", "is_superuser", "groups", "user_permissions"]}),
        ("Даты", {"fields": ["last_login", "date_joined"]}),
    ]
    add_fieldsets = [(None, {"fields": ["email", "password1", "password2"]})]


class QuestionForm(forms.ModelForm):
    def clean(self):
        data = super().clean()
        choices = data.get("choices")
        correct = data.get("correct")
        if not isinstance(choices, list) or not 2 <= len(choices) <= 5 or any(
            not isinstance(text, str) or not text.strip() for text in choices
        ):
            self.add_error("choices", 'Введите JSON-массив из 2–5 непустых строк.')
        elif correct is not None and correct >= len(choices):
            self.add_error("correct", "Индекс должен указывать на один из вариантов.")
        return data


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    form = QuestionForm
    list_display = ["ticket", "position", "text"]
    list_filter = ["ticket", "topics"]
    search_fields = ["text"]
    filter_horizontal = ["topics"]


admin.site.register(Ticket)
admin.site.register(Topic)
admin.site.site_header = "Управление тренажёром ПДД"
