from django.urls import path

from .views import (
    GroupBoxesView,
    Rootview,
    ConstraintsView,
    AddBoxesView,
    RemoveBoxesView,
    ShowBoxesView,
)

urlpatterns = [
    path("constraints/", ConstraintsView.as_view(), name="constraints"),
    path("add-boxes/", AddBoxesView.as_view(), name="add-boxes"),
    path("remove-boxes/", RemoveBoxesView.as_view(), name="remove-boxes"),
    path("show-boxes/", ShowBoxesView.as_view(), name="show-boxes"),
    path("group-boxes/", GroupBoxesView.as_view(), name="group-boxes"),
    path("", Rootview.as_view(), name="root"),
]
