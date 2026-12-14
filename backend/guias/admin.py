from django.contrib import admin

from .models import Guia


@admin.register(Guia)
class GuiaAdmin(admin.ModelAdmin):
    list_display = ("titulo", "categoria", "publicada", "veces_consultada", "fecha_actualizacion")
    list_filter = ("publicada", "categoria")
    search_fields = ("titulo",)
    readonly_fields = ("veces_consultada",)
