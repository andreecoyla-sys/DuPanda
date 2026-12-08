import json
import re
from decimal import Decimal, InvalidOperation
from django.shortcuts import render, get_object_or_404, redirect
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.contrib.admin.views.decorators import staff_member_required
from django.core.cache import cache
from .models import Perfume, Presentacion, Pedido, Categoria

MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB máximo por imagen
RATE_LIMIT_PEDIDOS = 5             # Máximo 5 pedidos por IP
RATE_LIMIT_VENTANA_SEG = 60        # Cada 60 segundos


def _obtener_ip_cliente(request):
    forwarded = request.META.get('HTTP_X_FORWARDED_FOR')
    if forwarded:
        return forwarded.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR', '0.0.0.0')


def _nombre_categoria_perfume(perfume):
    if perfume.categoria and perfume.categoria.activo:
        return perfume.categoria.nombre.upper()
    return (perfume.genero or 'UNISEX').upper()


def catalogo_view(request):
    perfumes_qs = Perfume.objects.filter(activo=True).select_related('categoria').prefetch_related('presentaciones')
    categorias_qs = Categoria.objects.filter(activo=True)
    productos_data = []

    for p in perfumes_qs:
        variantes = []
        for pres in p.presentaciones.filter(disponible=True):
            variantes.append({
                'label': pres.etiqueta_visible,
                'short': pres.tipo.upper(),
                'isDecant': pres.es_decant or ('ML' in pres.tipo.upper() and 'FRASCO' not in pres.tipo.upper()),
                'price': float(pres.precio),
                'oldPrice': float(pres.precio_anterior) if pres.precio_anterior else None,
            })

        if not variantes:
            variantes.append({
                'label': 'Frasco 100 ml',
                'short': 'FRASCO',
                'isDecant': False,
                'price': 0.0,
                'oldPrice': None,
            })

        cat_label = _nombre_categoria_perfume(p)
        productos_data.append({
            'id': p.id,
            'brand': p.marca.upper(),
            'name': p.nombre,
            'gender': cat_label,
            'category': cat_label,
            'badge': p.etiqueta.upper() if p.etiqueta else 'NUEVO',
            'stock': p.stock,
            'image': p.imagen_url,
            'description': p.descripcion,
            'notes': {
                'top': p.notas_salida or 'Consultar notas',
                'heart': p.notas_corazon or 'Consultar notas',
                'base': p.notas_fondo or 'Consultar notas',
            },
            'variants': variantes,
        })

    categorias_list = [
        {'id': c.id, 'nombre': c.nombre.upper(), 'slug': c.slug, 'orden': c.orden}
        for c in categorias_qs
    ]

    return render(request, 'catalogo/index.html', {
        'productos_data': productos_data,
        'categorias_data': categorias_list,
    })


@require_POST
def registrar_pedido(request):
    try:
        data = json.loads(request.body or '{}')

        honeypot = str(data.get('website_url', '') or data.get('empresa_ref', '')).strip()
        if honeypot:
            return JsonResponse({'ok': True, 'pedido_id': 0})

        ip = _obtener_ip_cliente(request)
        cache_key = f"dupanda_pedido_rl_{ip}"
        intentos = cache.get(cache_key, 0)
        if intentos >= RATE_LIMIT_PEDIDOS:
            return JsonResponse(
                {'ok': False, 'error': 'Demasiados intentos. Espera un minuto e inténtalo de nuevo.'},
                status=429
            )
        cache.set(cache_key, intentos + 1, timeout=RATE_LIMIT_VENTANA_SEG)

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
    perfumes_qs = Perfume.objects.all().select_related('categoria').prefetch_related('presentaciones')
    pedidos_qs = Pedido.objects.all()
    categorias_qs = Categoria.objects.all()

    categorias_list = [
        {
            'id': c.id,
            'nombre': c.nombre,
            'slug': c.slug,
            'orden': c.orden,
            'activo': c.activo,
        }
        for c in categorias_qs
    ]

    perfumes_list = []
    for p in perfumes_qs:
        presentaciones_list = []
        precios_map = {}
        for pres in p.presentaciones.all():
            tipo_upper = pres.tipo.upper()
            es_dec = pres.es_decant or ('ML' in tipo_upper and 'FRASCO' not in tipo_upper)
            item_pres = {
                'tipo': tipo_upper,
                'etiqueta_visible': pres.etiqueta_visible,
                'es_decant': es_dec,
                'precio': float(pres.precio),
                'anterior': float(pres.precio_anterior) if pres.precio_anterior is not None else '',
                'disponible': pres.disponible,
            }
            presentaciones_list.append(item_pres)
            precios_map[tipo_upper] = item_pres

        frasco_item = next((x for x in presentaciones_list if x['tipo'] == 'FRASCO'), None)
        precio_principal = frasco_item['precio'] if frasco_item else (
            presentaciones_list[0]['precio'] if presentaciones_list else 0.0
        )
        presentaciones_activas = [x['tipo'] for x in presentaciones_list if x['disponible']]
        cat_nombre = _nombre_categoria_perfume(p)

        perfumes_list.append({
            'id': p.id,
            'marca': p.marca,
            'nombre': p.nombre,
            'genero': cat_nombre,
            'categoria_id': p.categoria_id,
            'etiqueta': p.etiqueta,
            'stock': p.stock,
            'activo': p.activo,
            'imagen': p.imagen_url,
            'descripcion': p.descripcion,
            'notas_salida': p.notas_salida,
            'notas_corazon': p.notas_corazon,
            'notas_fondo': p.notas_fondo,
            'precio_principal': precio_principal,
            'presentaciones_texto': ', '.join(presentaciones_activas) if presentaciones_activas else 'FRASCO',
            'presentaciones_list': presentaciones_list,
            'precios_map': precios_map,
        })

    pedidos_pendientes = pedidos_qs.filter(estado='PENDIENTE').count()
    publicados_count = perfumes_qs.filter(activo=True).count()

    context = {
        'perfumes_data': perfumes_list,
        'categorias_data': categorias_list,
        'categorias': categorias_qs,
        'pedidos': pedidos_qs,
        'pedidos_pendientes': pedidos_pendientes,
        'publicados_count': publicados_count,
        'total_count': perfumes_qs.count(),
    }
    return render(request, 'catalogo/panel.html', context)


@staff_member_required(login_url='/admin/login/')
@require_POST
def panel_guardar_categoria(request):
    cat_id = request.POST.get('categoria_id', '').strip()
    nombre = request.POST.get('nombre', '').strip()[:60]
    try:
        orden = max(1, int(request.POST.get('orden') or 1))
    except ValueError:
        orden = 1
    activo = request.POST.get('activo') == 'on'

    if nombre:
        if cat_id:
            cat = get_object_or_404(Categoria, id=cat_id)
            cat.nombre = nombre
            cat.orden = orden
            cat.activo = activo
            cat.save()
        else:
            cat, created = Categoria.objects.get_or_create(
                nombre__iexact=nombre,
                defaults={'nombre': nombre, 'orden': orden, 'activo': activo}
            )
            if not created:
                cat.nombre = nombre
                cat.orden = orden
                cat.activo = activo
                cat.save()

    return redirect('panel')


@staff_member_required(login_url='/admin/login/')
@require_POST
def panel_toggle_categoria(request, categoria_id):
    cat = get_object_or_404(Categoria, id=categoria_id)
    cat.activo = not cat.activo
    cat.save(update_fields=['activo'])
    return JsonResponse({'ok': True, 'activo': cat.activo})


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

    categoria_id = request.POST.get('categoria_id', '').strip()
    if categoria_id:
        cat_obj = Categoria.objects.filter(id=categoria_id).first()
        perfume.categoria = cat_obj
        if cat_obj:
            upper_cat = cat_obj.nombre.upper()
            if upper_cat in dict(Perfume.GENERO_CHOICES):
                perfume.genero = upper_cat
    else:
        genero_val = request.POST.get('genero', 'UNISEX').strip().upper()
        perfume.genero = genero_val if genero_val in dict(Perfume.GENERO_CHOICES) else 'UNISEX'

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
        perfume.imagen = perfume.procesar_y_guardar_imagen(archivo_img)

    perfume.save()

    tipos_list = request.POST.getlist('pres_tipo')
    etiquetas_list = request.POST.getlist('pres_etiqueta')
    precios_list = request.POST.getlist('pres_precio')
    anteriores_list = request.POST.getlist('pres_anterior')
    decant_flags = request.POST.getlist('pres_es_decant_idx')

    perfume.presentaciones.all().delete()

    for idx, raw_precio in enumerate(precios_list):
        val_precio = (raw_precio or '').strip()
        if not val_precio:
            continue
        try:
            precio_dec = Decimal(val_precio)
            if precio_dec < 0:
                continue
        except InvalidOperation:
            continue

        raw_tipo = (tipos_list[idx] if idx < len(tipos_list) else '').strip().upper()[:30]
        if not raw_tipo:
            continue

        raw_etiqueta = (etiquetas_list[idx] if idx < len(etiquetas_list) else '').strip()[:50]
        if not raw_etiqueta:
            raw_etiqueta = 'Frasco 100 ml' if raw_tipo == 'FRASCO' else f"Decant {raw_tipo}"

        raw_ant = (anteriores_list[idx] if idx < len(anteriores_list) else '').strip()
        precio_ant_dec = None
        if raw_ant:
            try:
                precio_ant_dec = Decimal(raw_ant)
            except InvalidOperation:
                precio_ant_dec = None

        es_dec = str(idx) in decant_flags or ('ML' in raw_tipo and 'FRASCO' not in raw_tipo)

        Presentacion.objects.create(
            perfume=perfume,
            tipo=raw_tipo,
            etiqueta_visible=raw_etiqueta,
            es_decant=es_dec,
            precio=precio_dec,
            precio_anterior=precio_ant_dec,
            disponible=True,
        )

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