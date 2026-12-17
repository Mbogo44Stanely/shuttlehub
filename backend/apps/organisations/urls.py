from django.urls import path
from .views import OrganisationListCreateView
urlpatterns = [path("", OrganisationListCreateView.as_view())]
