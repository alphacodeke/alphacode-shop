"""
URL configuration for alphacode_shop project.
"""
from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('mpesa_app.urls')),
]