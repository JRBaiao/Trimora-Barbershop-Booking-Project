from django.urls import path

from . import views

urlpatterns = [
    path("session/", views.SessionView.as_view(), name="account-session"),
    path("csrf/", views.CsrfTokenView.as_view(), name="account-csrf"),
    path("register/", views.RegisterView.as_view(), name="account-register"),
    path("login/", views.LoginView.as_view(), name="account-login"),
    path("logout/", views.LogoutView.as_view(), name="account-logout"),
    path("appointments/", views.MyAppointmentsView.as_view(), name="account-appointments"),
    path("profile/", views.ProfileView.as_view(), name="account-profile"),
    path("password/", views.ChangePasswordView.as_view(), name="account-password"),
    path("delete/", views.DeleteAccountView.as_view(), name="account-delete"),
    path("password-reset/", views.PasswordResetRequestView.as_view(), name="account-password-reset"),
    path(
        "password-reset/confirm/",
        views.PasswordResetConfirmView.as_view(),
        name="account-password-reset-confirm",
    ),
]
