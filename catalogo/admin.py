from django.contrib import admin
from django.utils.html import format_html
from .models import Perfume, Presentacion, Pedido

admin.site.site_header = "Du Panda — Administración"
admin.site.site_title = "Du Panda Admin"
admin.site.index_title = "Gestión de Catálogo, Decants y Stock"


class PresentacionInline(admin.TabularInline):
    model = Presentacion
    extra = 4


@admin.register(Perfume)
class PerfumeAdmin(admin.ModelAdmin):
    list_display = ('miniatura', 'marca', 'nombre', 'genero', 'etiqueta', 'stock', 'activo')
    list_editable = ('stock', 'etiqueta', 'activo')
    list_filter = ('genero', 'marca', 'activo')
    search_fields = ('nombre', 'marca', 'notas_salida', 'notas_corazon', 'notas_fondo')
    inlines = [PresentacionInline]

    def miniatura(self, obj):
        if obj.imagen:
            return format_html('<img src="{}" style="width:42px; height:42px; object-fit:contain; border-radius:6px; background:#FAF7F2; padding:2px;" />', obj.imagen.url)
        return "-"
    miniatura.short_description = "Foto"


@admin.register(Pedido)
class PedidoAdmin(admin.ModelAdmin):
    list_display = ('id', 'cliente', 'telefono', 'tipo_entrega', 'total', 'estado', 'fecha')
    list_editable = ('estado',)
    list_filter = ('estado', 'tipo_entrega', 'metodo_pago')
    search_fields = ('cliente', 'telefono', 'detalle_productos')