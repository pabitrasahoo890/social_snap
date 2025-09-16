# accounts/urls.py

from django.urls import path
from . import views

app_name = 'accounts'

urlpatterns = [
    path('register/', views.RegisterView.as_view(), name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    # path('verify-email/', views.VerifyEmailView.as_view(), name='verify_email'),
    path('verify/<uidb64>/<token>/', views.VerifyEmailView.as_view(), name='verify_email_confirm'),
    path('password-reset/', views.password_reset, name='password_reset'),
    path('password-reset/done/', views.password_reset_done, name='password_reset_done'),
    path('reset/<uidb64>/<token>/', views.password_reset_confirm, name='password_reset_confirm'),
    path('reset/done/', views.password_reset_complete, name='password_reset_complete'),
    # path('settings/', views.account_settings, name='settings'),
    # path('settings/password/', views.change_password, name='change_password'),
    # path('settings/email/', views.change_email, name='change_email'),
    path('token/', views.get_token, name='token_obtain'),  # New JWT endpoint
]