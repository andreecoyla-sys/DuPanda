import os
from io import BytesIO
from django.db import models
from django.core.files.base import ContentFile
from PIL import Image, ImageOps


class Perfume(models.Model):
    GENERO_CHOICES = [
        ('HOMBRE', 'Hombre'),
        ('MUJER', 'Mujer'),
        ('UNISEX', 'Unisex'),
        ('NIÑO', 'Niño'),
    ]

    marca = models.CharField(max_length=80, help_text="Ej: Lattafa, Armaf, Afnan, Al Haramain")
    nombre = models.CharField(max_length=150)
    genero = models.CharField(max_length=15, choices=GENERO_CHOICES, default='UNISEX')
    etiqueta = models.CharField(max_length=30, default='NUEVO', blank=True, help_text="Ej: TOP VENTAS, VIRAL, CLÁSICO")
    imagen = models.ImageField(upload_to='perfumes/')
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

    def _optimizar_imagen(self):
        if not self.imagen:
            return
        try:
            self.imagen.seek(0)
            img = Image.open(self.imagen)
            img = ImageOps.exif_transpose(img)

            if img.mode not in ("RGB", "RGBA"):
                img = img.convert("RGB")

            max_width = 1000
            if img.width > max_width:
                ratio = max_width / float(img.width)
                new_height = int(img.height * ratio)
                img = img.resize((max_width, new_height), Image.Resampling.LANCZOS)

            buffer = BytesIO()
            if img.mode == "RGBA":
                img.save(buffer, format="WEBP", quality=78, method=6)
                ext = ".webp"
            else:
                img.save(buffer, format="WEBP", quality=78, method=6)
                ext = ".webp"

            base_name = os.path.splitext(os.path.basename(self.imagen.name or "perfume"))[0]
            new_filename = f"{base_name}{ext}"
            self.imagen.save(new_filename, ContentFile(buffer.getvalue()), save=False)
        except Exception:
            pass

    def save(self, *args, **kwargs):
        old_imagen = None
        imagen_cambiada = False

        if self.pk:
            try:
                old_obj = Perfume.objects.get(pk=self.pk)
                old_imagen = old_obj.imagen
                imagen_cambiada = bool(self.imagen and old_imagen and self.imagen.name != old_imagen.name)
            except Perfume.DoesNotExist:
                pass

        if self.imagen and (not self.pk or imagen_cambiada):
            self._optimizar_imagen()

        super().save(*args, **kwargs)

        if imagen_cambiada and old_imagen:
            try:
                if os.path.isfile(old_imagen.path):
                    os.remove(old_imagen.path)
            except Exception:
                pass

    def delete(self, *args, **kwargs):
        old_imagen = self.imagen
        super().delete(*args, **kwargs)
        if old_imagen:
            try:
                if os.path.isfile(old_imagen.path):
                    os.remove(old_imagen.path)
            except Exception:
                pass


class Presentacion(models.Model):
    TIPO_CHOICES = [
        ('FRASCO', 'Frasco Sellado'),
        ('10 ML', 'Decant 10 ml'),
        ('20 ML', 'Decant 20 ml'),
        ('30 ML', 'Decant 30 ml'),
    ]

    perfume = models.ForeignKey(Perfume, related_name='presentaciones', on_delete=models.CASCADE)
    tipo = models.CharField(max_length=15, choices=TIPO_CHOICES, default='FRASCO')
    etiqueta_visible = models.CharField(max_length=40, help_text="Ej: Frasco 100 ml o Decant 10 ml")
    precio = models.DecimalField(max_digits=8, decimal_places=2)
    precio_anterior = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    disponible = models.BooleanField(default=True)

    class Meta:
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