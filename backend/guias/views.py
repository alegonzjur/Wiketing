from django.db.models import F
from rest_framework import viewsets
from rest_framework.response import Response

from .models import Guia
from .serializers import GuiaListSerializer, GuiaDetailSerializer, GuiaWriteSerializer


class GuiaViewSet(viewsets.ModelViewSet):
    queryset = Guia.objects.select_related("categoria", "autor")
    filterset_fields = ["categoria", "publicada"]
    search_fields = ["titulo"]

    def get_serializer_class(self):
        if self.action == "list":
            return GuiaListSerializer
        if self.action in ("create", "update", "partial_update"):
            return GuiaWriteSerializer
        return GuiaDetailSerializer

    def perform_create(self, serializer):
        serializer.save(autor=self.request.user)

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        # Solo cuenta abrir una guía publicada para leerla: no los borradores
        # ni la carga del formulario de edición (que manda ?edicion=1).
        if instance.publicada and request.query_params.get("edicion") != "1":
            # F() para que dos aperturas simultáneas no se pisen.
            Guia.objects.filter(pk=instance.pk).update(veces_consultada=F("veces_consultada") + 1)
            instance.refresh_from_db(fields=["veces_consultada"])
        return Response(self.get_serializer(instance).data)
