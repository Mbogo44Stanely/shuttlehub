from django.urls import path
from . import session_views
from .views import RegisterView, MeView
urlpatterns = [
    path("csrf/", session_views.csrf_token),
    path("login/", session_views.session_login),
    path("logout/", session_views.session_logout),path("register/", RegisterView.as_view()), path("me/", MeView.as_view())]
