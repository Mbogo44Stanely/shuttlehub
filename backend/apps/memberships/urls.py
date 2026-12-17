from django.urls import path
from .views import MyMembershipsView, MyAffiliationsView
urlpatterns = [path("", MyMembershipsView.as_view()), path("affiliations/", MyAffiliationsView.as_view())]
