from rest_framework import serializers

from categorias.serializers import CategoriaSerializer
from tickets.serializers import UsuarioResumenSerializer
from .models import Guia


class GuiaListSerializer(serializers.ModelSerializer):
    """Para listados y resultados de búsqueda: sin `contenido`, que puede ser largo."""

    categoria = CategoriaSerializer(read_only=True)
    autor = UsuarioResumenSerializer(read_only=True)

    class Meta:
        model = Guia
        fields = [
            "id", "titulo", "categoria", "autor", "publicada",
            "veces_consultada", "fecha_creacion", "fecha_actualizacion",
        ]


class GuiaDetailSerializer(GuiaListSerializer):
    class Meta(GuiaListSerializer.Meta):
        fields = GuiaListSerializer.Meta.fields + ["contenido"]


class GuiaWriteSerializer(serializers.ModelSerializer):
    """Solo IDs. `autor` lo pone la vista desde request.user y
    `veces_consultada` solo lo cambia el retrieve (guias/views.py)."""

    class Meta:
        model = Guia
        fields = ["id", "titulo", "contenido", "categoria", "publicada"]
        read_only_fields = ["id"]
