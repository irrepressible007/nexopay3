from django.urls import path

from . import views

app_name = "registrations"

urlpatterns = [
    path("events/<slug:slug>/register/", views.register, name="register"),
    path("registrations/<str:reference>/", views.detail, name="detail"),
    path("registrations/<str:reference>/pay/", views.pay, name="pay"),
    path("registrations/<str:reference>/files/<str:qid>/", views.answer_file, name="file"),
]
