from django.conf import settings
from django.db import models


class Guia(models.Model):
    """
    Guía de la base de conocimiento, escrita en Markdown.

    Nace como borrador (`publicada=False`): los borradores no aparecen en la
    búsqueda unificada (busqueda/views.py). `veces_consultada` solo sube al
    abrir una guía publicada, nunca al buscarla ni al editarla (guias/views.py).
    """

    titulo = models.CharField(max_length=200)
    contenido = models.TextField(blank=True, help_text="Markdown.")
    categoria = models.ForeignKey(
        "categorias.Categoria",
        on_delete=models.PROTECT,  # misma regla que los tickets
        related_name="guias",
    )
    autor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="guias",
    )
    publicada = models.BooleanField(default=False)
    veces_consultada = models.PositiveIntegerField(default=0)

    fecha_creacion = models.DateTimeField(auto_now_add=True)
    fecha_actualizacion = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Guía"
        verbose_name_plural = "Guías"
        ordering = ["-fecha_actualizacion"]

    def __str__(self):
        return self.titulo
