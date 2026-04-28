
from django.contrib import admin
from django.urls import path, include
from django.conf.urls.static import static

from myproject import settings

urlpatterns = [
    path('admin/', admin.site.urls,name='admin'),
    path('', include('app1.urls')), 
] + static(settings.MEDIA_URL,document_root=settings.MEDIA_ROOT)
