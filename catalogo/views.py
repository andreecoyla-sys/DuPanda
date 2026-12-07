import json
import re
from decimal import Decimal, InvalidOperation
from django.shortcuts import render, get_object_or_404, redirect
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.contrib.admin.views.decorators import staff_member_required
from django.core.cache import cache
from .models import Perfume, Presentacion, Pedido

MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB máximo por imagen
RATE_LIMIT_PEDIDOS = 5             # Máximo 5 pedidos por IP
RATE_LIMIT_VENTANA_SEG = 60        # Cada 60 segundos


def _obtener_ip_cliente(request):
    forwarded = request.META.get('HTTP_X_FORWARDED_FOR')
    if forwarded:
        return forwarded.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR', '0.0.0.0')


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
        data = json.loads(request.body or '{}')

        # 1. Honeypot anti-bots: si un bot llena el campo oculto, respondemos OK sin guardar
        honeypot = str(data.get('website_url', '') or data.get('empresa_ref', '')).strip()
        if honeypot:
            return JsonResponse({'ok': True, 'pedido_id': 0})

        # 2. Rate limiting por IP
        ip = _obtener_ip_cliente(request)
        cache_key = f"dupanda_pedido_rl_{ip}"
        intentos = cache.get(cache_key, 0)
        if intentos >= RATE_LIMIT_PEDIDOS:
            return JsonResponse(
                {'ok': False, 'error': 'Demasiados intentos. Espera un minuto e inténtalo de nuevo.'},
                status=429
            )
        cache.set(cache_key, intentos + 1, timeout=RATE_LIMIT_VENTANA_SEG)

        # 3. Validación y limpieza de campos
        cliente = str(data.get('cliente', '')).strip()[:120]
        telefono = str(data.get('telefono', '')).strip()[:30]
        tipo_entrega = str(data.get('tipo_entrega', '')).strip()[:40]
        detalle_entrega = str(data.get('detalle_entrega', '')).strip()[:500]
        metodo_pago = str(data.get('metodo_pago', '')).strip()[:40]
        detalle_productos = str(data.get('detalle_productos', '')).strip()[:3000]

        if not cliente or not telefono or not detalle_productos:
            return JsonResponse({'ok': False, 'error': 'Datos del pedido incompletos.'}, status=400)

        if not re.fullmatch(r'[\d\s+\-()]{6,25}', telefono):
            return JsonResponse({'ok': False, 'error': 'Teléfono inválido.'}, status=400)

        try:
            total = Decimal(str(data.get('total', '0')))
        except (InvalidOperation, ValueError):
            return JsonResponse({'ok': False, 'error': 'Total inválido.'}, status=400)

        if total <= 0 or total > Decimal('999999.99'):
            return JsonResponse({'ok': False, 'error': 'Monto fuera de rango.'}, status=400)

        pedido = Pedido.objects.create(
            cliente=cliente,
            telefono=telefono,
            tipo_entrega=tipo_entrega,
            detalle_entrega=detalle_entrega,
            metodo_pago=metodo_pago,
            detalle_productos=detalle_productos,
            total=total,
        )
        return JsonResponse({'ok': True, 'pedido_id': pedido.id})
    except json.JSONDecodeError:
        return JsonResponse({'ok': False, 'error': 'JSON inválido.'}, status=400)
    except Exception:
        return JsonResponse({'ok': False, 'error': 'No se pudo registrar el pedido.'}, status=400)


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

    perfume.marca = request.POST.get('marca', '').strip()[:80]
    perfume.nombre = request.POST.get('nombre', '').strip()[:150]
    perfume.genero = request.POST.get('genero', 'UNISEX')
    perfume.etiqueta = request.POST.get('etiqueta', 'NUEVO').strip()[:30]
    try:
        perfume.stock = max(0, int(request.POST.get('stock') or 0))
    except ValueError:
        perfume.stock = 0
    perfume.descripcion = request.POST.get('descripcion', '').strip()
    perfume.notas_salida = request.POST.get('notas_salida', '').strip()[:255]
    perfume.notas_corazon = request.POST.get('notas_corazon', '').strip()[:255]
    perfume.notas_fondo = request.POST.get('notas_fondo', '').strip()[:255]
    perfume.activo = request.POST.get('activo') == 'on'

    archivo_img = request.FILES.get('imagen')
    if archivo_img:
        if archivo_img.size > MAX_UPLOAD_BYTES:
            return redirect('panel')
        perfume.imagen = archivo_img

    perfume.save()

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
            try:
                precio_dec = Decimal(val_precio)
                if precio_dec < 0:
                    continue
            except InvalidOperation:
                continue

            pres, _ = Presentacion.objects.get_or_create(
                perfume=perfume,
                tipo=tipo,
                defaults={'etiqueta_visible': etiqueta_vis, 'precio': precio_dec}
            )
            pres.etiqueta_visible = etiqueta_vis
            pres.precio = precio_dec
            if val_ant:
                try:
                    pres.precio_anterior = Decimal(val_ant)
                except InvalidOperation:
                    pres.precio_anterior = None
            else:
                pres.precio_anterior = None
            pres.disponible = True
            pres.save()
        else:
            Presentacion.objects.filter(perfume=perfume, tipo=tipo).delete()

    return redirect('panel')


@staff_member_required(login_url='/admin/login/')
@require_POST
def panel_actualizar_stock(request, perfume_id):
    perfume = get_object_or_404(Perfume, id=perfume_id)
    data = json.loads(request.body or '{}')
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
    data = json.loads(request.body or '{}')
    pedido.estado = data.get('estado', 'PENDIENTE')
    pedido.save(update_fields=['estado'])
    return JsonResponse({'ok': True})