from django.contrib import admin
from django.urls import path
from django.conf import settings
from django.conf.urls.static import static
from catalogo import views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', views.catalogo_view, name='catalogo'),
    path('api/pedido/', views.registrar_pedido, name='registrar_pedido'),

    # Panel visual estilo DSCLUB adaptado a Du Panda
    path('panel/', views.panel_view, name='panel'),
    path('panel/guardar/', views.panel_guardar_perfume, name='panel_guardar_perfume'),
    path('panel/stock/<int:perfume_id>/', views.panel_actualizar_stock, name='panel_actualizar_stock'),
    path('panel/visible/<int:perfume_id>/', views.panel_toggle_visible, name='panel_toggle_visible'),
    path('panel/borrar/<int:perfume_id>/', views.panel_borrar_perfume, name='panel_borrar_perfume'),
    path('panel/pedido/<int:pedido_id>/', views.panel_estado_pedido, name='panel_estado_pedido'),
    path('panel/categoria/guardar/', views.panel_guardar_categoria, name='panel_guardar_categoria'),
    path('panel/categoria/<int:categoria_id>/visible/', views.panel_toggle_categoria, name='panel_toggle_categoria'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)