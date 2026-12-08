import os
import uuid
from io import BytesIO
from urllib.parse import quote
from django.utils.text import slugify
import requests
from django.conf import settings
from django.db import models
from PIL import Image, ImageOps


def _subir_a_supabase(ruta_relativa: str, contenido_bytes: bytes, content_type: str = 'image/webp') -> bool:
    if not settings.USE_SUPABASE_STORAGE:
        return False
    ruta_limpia = ruta_relativa.lstrip('/')
    url = f"{settings.SUPABASE_URL}/storage/v1/object/{settings.SUPABASE_BUCKET}/{quote(ruta_limpia)}"
    headers = {
        'Authorization': f"Bearer {settings.SUPABASE_SERVICE_KEY}",
        'apikey': settings.SUPABASE_SERVICE_KEY,
        'Content-Type': content_type,
        'x-upsert': 'true',
    }
    resp = requests.post(url, data=contenido_bytes, headers=headers, timeout=20)
    return resp.status_code in (200, 201)


def _borrar_de_supabase(ruta_relativa: str) -> None:
    if not settings.USE_SUPABASE_STORAGE or not ruta_relativa:
        return
    ruta_limpia = ruta_relativa.lstrip('/')
    url = f"{settings.SUPABASE_URL}/storage/v1/object/{settings.SUPABASE_BUCKET}/{quote(ruta_limpia)}"
    headers = {
        'Authorization': f"Bearer {settings.SUPABASE_SERVICE_KEY}",
        'apikey': settings.SUPABASE_SERVICE_KEY,
    }
    try:
        requests.delete(url, headers=headers, timeout=15)
    except Exception:
        pass


class Categoria(models.Model):
    nombre = models.CharField(max_length=60, unique=True)
    slug = models.SlugField(max_length=70, unique=True, blank=True)
    orden = models.PositiveIntegerField(default=1)
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ['orden', 'nombre']
        verbose_name = "Categoría"
        verbose_name_plural = "Categorías"

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.nombre) or 'categoria'
            slug_candidato = base_slug
            contador = 1
            while Categoria.objects.filter(slug=slug_candidato).exclude(pk=self.pk).exists():
                contador += 1
                slug_candidato = f"{base_slug}-{contador}"
            self.slug = slug_candidato
        super().save(*args, **kwargs)

    def __str__(self):
        return self.nombre


class Perfume(models.Model):
    GENERO_CHOICES = [
        ('HOMBRE', 'Hombre'),
        ('MUJER', 'Mujer'),
        ('UNISEX', 'Unisex'),
        ('NIÑO', 'Niño'),
    ]

    marca = models.CharField(max_length=80, help_text="Ej: Lattafa, Armaf, Afnan, Al Haramain")
    nombre = models.CharField(max_length=150)
    categoria = models.ForeignKey(
        Categoria,
        related_name='perfumes',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    genero = models.CharField(max_length=15, choices=GENERO_CHOICES, default='UNISEX')
    etiqueta = models.CharField(max_length=30, default='NUEVO', blank=True, help_text="Ej: TOP VENTAS, VIRAL, CLÁSICO")
    imagen = models.CharField(max_length=255, blank=True, help_text="Ruta relativa de la imagen optimizada")
    stock = models.PositiveIntegerField(default=10, help_text="Unidades disponibles")
    descripcion = models.TextField(blank=True)

    # Pirámide olfativa
    notas_salida = models.CharField(max_length=255, blank=True)
    notas_corazon = models.CharField(max_length=255, blank=True)
    notas_fondo = models.CharField(max_length=255, blank=True)

    activo = models.BooleanField(default=True)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-creado']
        verbose_name = "Perfume"
        verbose_name_plural = "Perfumes"

    def __str__(self):
        return f"{self.marca} - {self.nombre}"

    @property
    def imagen_url(self) -> str:
        if not self.imagen:
            return ''
        if str(self.imagen).startswith(('http://', 'https://')):
            return str(self.imagen)
        ruta_limpia = str(self.imagen).lstrip('/')
        if settings.USE_SUPABASE_STORAGE:
            return f"{settings.SUPABASE_URL}/storage/v1/object/public/{settings.SUPABASE_BUCKET}/{quote(ruta_limpia)}"
        return f"{settings.MEDIA_URL}{ruta_limpia}"

    def procesar_y_guardar_imagen(self, archivo_subido) -> str:
        img = Image.open(archivo_subido)
        img = ImageOps.exif_transpose(img)

        if img.mode not in ('RGB', 'RGBA'):
            img = img.convert('RGB')

        max_width = 1000
        if img.width > max_width:
            ratio = max_width / float(img.width)
            new_height = int(img.height * ratio)
            img = img.resize((max_width, new_height), Image.Resampling.LANCZOS)

        buffer = BytesIO()
        img.save(buffer, format='WEBP', quality=78, method=6)
        data_bytes = buffer.getvalue()

        nombre_base = os.path.splitext(os.path.basename(getattr(archivo_subido, 'name', 'perfume')))[0]
        nombre_seguro = "".join(c if c.isalnum() or c in ('-', '_') else '_' for c in nombre_base)[:40] or 'perfume'
        ruta_relativa = f"perfumes/{nombre_seguro}_{uuid.uuid4().hex[:8]}.webp"

        if settings.USE_SUPABASE_STORAGE:
            ok = _subir_a_supabase(ruta_relativa, data_bytes, 'image/webp')
            if not ok:
                raise RuntimeError("No se pudo subir la imagen a Supabase Storage.")
        else:
            destino_local = os.path.join(settings.MEDIA_ROOT, ruta_relativa)
            os.makedirs(os.path.dirname(destino_local), exist_ok=True)
            with open(destino_local, 'wb') as f:
                f.write(data_bytes)

        return ruta_relativa

    def save(self, *args, **kwargs):
        imagen_anterior = None
        if self.pk:
            try:
                ant = Perfume.objects.get(pk=self.pk)
                if ant.imagen and ant.imagen != self.imagen:
                    imagen_anterior = ant.imagen
            except Perfume.DoesNotExist:
                pass

        super().save(*args, **kwargs)

        if imagen_anterior:
            if settings.USE_SUPABASE_STORAGE:
                _borrar_de_supabase(imagen_anterior)
            else:
                ruta_local = os.path.join(settings.MEDIA_ROOT, str(imagen_anterior).lstrip('/'))
                if os.path.isfile(ruta_local):
                    try:
                        os.remove(ruta_local)
                    except Exception:
                        pass

    def delete(self, *args, **kwargs):
        ruta_img = self.imagen
        super().delete(*args, **kwargs)
        if ruta_img:
            if settings.USE_SUPABASE_STORAGE:
                _borrar_de_supabase(ruta_img)
            else:
                ruta_local = os.path.join(settings.MEDIA_ROOT, str(ruta_img).lstrip('/'))
                if os.path.isfile(ruta_local):
                    try:
                        os.remove(ruta_local)
                    except Exception:
                        pass


class Presentacion(models.Model):
    perfume = models.ForeignKey(Perfume, related_name='presentaciones', on_delete=models.CASCADE)
    tipo = models.CharField(
        max_length=30,
        default='FRASCO',
        help_text="Código o ml, ej: FRASCO, 5 ML, 10 ML, 15 ML, 50 ML"
    )
    etiqueta_visible = models.CharField(max_length=50, help_text="Ej: Frasco 100 ml o Decant 15 ml")
    es_decant = models.BooleanField(default=False)
    precio = models.DecimalField(max_digits=8, decimal_places=2)
    precio_anterior = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    disponible = models.BooleanField(default=True)

    class Meta:
        ordering = ['id']
        verbose_name = "Presentación / Decant"
        verbose_name_plural = "Presentaciones / Decants"

    def __str__(self):
        return f"{self.perfume.nombre} ({self.etiqueta_visible} - S/ {self.precio})"


class Pedido(models.Model):
    ESTADO_CHOICES = [
        ('PENDIENTE', 'Pendiente'),
        ('PAGADO', 'Pagado'),
        ('ENTREGADO', 'Entregado'),
        ('CANCELADO', 'Cancelado'),
    ]

    cliente = models.CharField(max_length=120)
    telefono = models.CharField(max_length=30)
    tipo_entrega = models.CharField(max_length=40)
    detalle_entrega = models.TextField()
    metodo_pago = models.CharField(max_length=40)
    detalle_productos = models.TextField()
    total = models.DecimalField(max_digits=9, decimal_places=2)
    estado = models.CharField(max_length=20, choices=ESTADO_CHOICES, default='PENDIENTE')
    fecha = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-fecha']
        verbose_name = "Pedido"
        verbose_name_plural = "Pedidos"

    def __str__(self):
        return f"Pedido #{self.id} - {self.cliente} (S/ {self.total})"