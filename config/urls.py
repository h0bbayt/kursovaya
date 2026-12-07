from django.contrib import admin
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path

from trainer import views
from trainer.forms import LoginForm

urlpatterns = [
    path("", views.home, name="home"),
    path("exam/", views.overview, {"mode": "exam"}, name="exam"),
    path("marathon/", views.overview, {"mode": "marathon"}, name="marathon"),
    path("topics/", views.topics, name="topics"),
    path("tickets/", views.tickets, name="tickets"),
    path("start/<str:mode>/", views.start, name="start"),
    path("start/<str:mode>/<int:pk>/", views.start, name="start_selected"),
    path("attempt/<uuid:pk>/", views.attempt_view, name="attempt"),
    path("attempt/<uuid:pk>/result/", views.result, name="result"),
    path("attempt/<uuid:pk>/review/", views.review, name="review"),
    path("mistakes/", views.mistakes, name="mistakes"),
    path("mistakes/clear/", views.clear_mistakes, name="clear_mistakes"),
    path("profile/", views.profile, name="profile"),
    path("login/", LoginView.as_view(authentication_form=LoginForm, redirect_authenticated_user=True), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("register/", views.register, name="register"),
    path("admin/", admin.site.urls),
]
