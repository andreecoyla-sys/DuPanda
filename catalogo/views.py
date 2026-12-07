import json
from decimal import Decimal
from django.shortcuts import render, get_object_or_404, redirect
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.contrib.admin.views.decorators import staff_member_required
from .models import Perfume, Presentacion, Pedido


def catalogo_view(request):
    perfumes_qs = Perfume.objects.filter(activo=True).prefetch_related('presentaciones')
    productos_data = []

    for p in perfumes_qs:
        variantes = []
        for pres in p.presentaciones.filter(disponible=True):
            variantes.append({
                'label': pres.etiqueta_visible,
                'short': pres.tipo,
                'price': float(pres.precio),
                'oldPrice': float(pres.precio_anterior) if pres.precio_anterior else None,
            })

        if not variantes:
            variantes.append({
                'label': 'Frasco 100 ml',
                'short': 'FRASCO',
                'price': 0.0,
                'oldPrice': None,
            })

        productos_data.append({
            'id': p.id,
            'brand': p.marca.upper(),
            'name': p.nombre,
            'gender': p.genero,
            'badge': p.etiqueta.upper() if p.etiqueta else 'NUEVO',
            'stock': p.stock,
            'image': p.imagen.url if p.imagen else '',
            'description': p.descripcion,
            'notes': {
                'top': p.notas_salida or 'Consultar notas',
                'heart': p.notas_corazon or 'Consultar notas',
                'base': p.notas_fondo or 'Consultar notas',
            },
            'variants': variantes,
        })

    return render(request, 'catalogo/index.html', {'productos_data': productos_data})


@require_POST
def registrar_pedido(request):
    try:
        data = json.loads(request.body)
        pedido = Pedido.objects.create(
            cliente=data.get('cliente', ''),
            telefono=data.get('telefono', ''),
            tipo_entrega=data.get('tipo_entrega', ''),
            detalle_entrega=data.get('detalle_entrega', ''),
            metodo_pago=data.get('metodo_pago', ''),
            detalle_productos=data.get('detalle_productos', ''),
            total=data.get('total', 0),
        )
        return JsonResponse({'ok': True, 'pedido_id': pedido.id})
    except Exception as e:
        return JsonResponse({'ok': False, 'error': str(e)}, status=400)


# ============================================================
# PANEL PERSONALIZADO DEL DUEÑO (/panel/)
# ============================================================
@staff_member_required(login_url='/admin/login/')
def panel_view(request):
    perfumes_qs = Perfume.objects.all().prefetch_related('presentaciones')
    pedidos_qs = Pedido.objects.all()

    perfumes_list = []
    for p in perfumes_qs:
        precios_map = {}
        for pres in p.presentaciones.all():
            precios_map[pres.tipo] = {
                'precio': float(pres.precio),
                'anterior': float(pres.precio_anterior) if pres.precio_anterior else '',
                'disponible': pres.disponible,
            }

        precio_principal = precios_map.get('FRASCO', {}).get('precio', 0.0)
        presentaciones_activas = [k for k, v in precios_map.items() if v.get('disponible')]

        perfumes_list.append({
            'id': p.id,
            'marca': p.marca,
            'nombre': p.nombre,
            'genero': p.genero,
            'etiqueta': p.etiqueta,
            'stock': p.stock,
            'activo': p.activo,
            'imagen': p.imagen.url if p.imagen else '',
            'descripcion': p.descripcion,
            'notas_salida': p.notas_salida,
            'notas_corazon': p.notas_corazon,
            'notas_fondo': p.notas_fondo,
            'precio_principal': precio_principal,
            'presentaciones_texto': ', '.join(presentaciones_activas) if presentaciones_activas else 'FRASCO',
            'precios_map': precios_map,
        })

    pedidos_pendientes = pedidos_qs.filter(estado='PENDIENTE').count()
    publicados_count = perfumes_qs.filter(activo=True).count()

    context = {
        'perfumes_data': perfumes_list,
        'pedidos': pedidos_qs,
        'pedidos_pendientes': pedidos_pendientes,
        'publicados_count': publicados_count,
        'total_count': perfumes_qs.count(),
    }
    return render(request, 'catalogo/panel.html', context)


@staff_member_required(login_url='/admin/login/')
@require_POST
def panel_guardar_perfume(request):
    perfume_id = request.POST.get('perfume_id')
    if perfume_id:
        perfume = get_object_or_404(Perfume, id=perfume_id)
    else:
        perfume = Perfume()

    perfume.marca = request.POST.get('marca', '').strip()
    perfume.nombre = request.POST.get('nombre', '').strip()
    perfume.genero = request.POST.get('genero', 'UNISEX')
    perfume.etiqueta = request.POST.get('etiqueta', 'NUEVO').strip()
    perfume.stock = int(request.POST.get('stock') or 0)
    perfume.descripcion = request.POST.get('descripcion', '').strip()
    perfume.notas_salida = request.POST.get('notas_salida', '').strip()
    perfume.notas_corazon = request.POST.get('notas_corazon', '').strip()
    perfume.notas_fondo = request.POST.get('notas_fondo', '').strip()
    perfume.activo = request.POST.get('activo') == 'on'

    if request.FILES.get('imagen'):
        perfume.imagen = request.FILES['imagen']

    perfume.save()

    # Guardar las 4 presentaciones (Frasco, 10 ml, 20 ml, 30 ml)
    config_presentaciones = [
        ('FRASCO', 'Frasco 100 ml', 'precio_frasco', 'anterior_frasco'),
        ('10 ML', 'Decant 10 ml', 'precio_10', 'anterior_10'),
        ('20 ML', 'Decant 20 ml', 'precio_20', 'anterior_20'),
        ('30 ML', 'Decant 30 ml', 'precio_30', 'anterior_30'),
    ]

    for tipo, etiqueta_vis, campo_precio, campo_ant in config_presentaciones:
        val_precio = request.POST.get(campo_precio, '').strip()
        val_ant = request.POST.get(campo_ant, '').strip()

        if val_precio:
            pres, _ = Presentacion.objects.get_or_create(
                perfume=perfume,
                tipo=tipo,
                defaults={'etiqueta_visible': etiqueta_vis, 'precio': Decimal(val_precio)}
            )
            pres.etiqueta_visible = etiqueta_vis
            pres.precio = Decimal(val_precio)
            pres.precio_anterior = Decimal(val_ant) if val_ant else None
            pres.disponible = True
            pres.save()
        else:
            Presentacion.objects.filter(perfume=perfume, tipo=tipo).delete()

    return redirect('panel')


@staff_member_required(login_url='/admin/login/')
@require_POST
def panel_actualizar_stock(request, perfume_id):
    perfume = get_object_or_404(Perfume, id=perfume_id)
    data = json.loads(request.body)
    nuevo_stock = max(0, int(data.get('stock', 0)))
    perfume.stock = nuevo_stock
    perfume.save(update_fields=['stock'])
    return JsonResponse({'ok': True, 'stock': perfume.stock})


@staff_member_required(login_url='/admin/login/')
@require_POST
def panel_toggle_visible(request, perfume_id):
    perfume = get_object_or_404(Perfume, id=perfume_id)
    perfume.activo = not perfume.activo
    perfume.save(update_fields=['activo'])
    return JsonResponse({'ok': True, 'activo': perfume.activo})


@staff_member_required(login_url='/admin/login/')
@require_POST
def panel_borrar_perfume(request, perfume_id):
    perfume = get_object_or_404(Perfume, id=perfume_id)
    perfume.delete()
    return JsonResponse({'ok': True})


@staff_member_required(login_url='/admin/login/')
@require_POST
def panel_estado_pedido(request, pedido_id):
    pedido = get_object_or_404(Pedido, id=pedido_id)
    data = json.loads(request.body)
    pedido.estado = data.get('estado', 'PENDIENTE')
    pedido.save(update_fields=['estado'])
    return JsonResponse({'ok': True})