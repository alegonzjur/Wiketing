from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from categorias.models import Categoria
from .models import Guia

Usuario = get_user_model()


class GuiaModeloTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.usuario = Usuario.objects.create_user(username="autor", password="x")
        cls.categoria = Categoria.objects.create(nombre="Cuentas")

    def crear(self, **kwargs):
        datos = dict(titulo="Guía", categoria=self.categoria, autor=self.usuario)
        datos.update(kwargs)
        return Guia.objects.create(**datos)

    def test_nace_como_borrador_sin_consultas(self):
        g = self.crear(titulo="Configurar MFA")
        self.assertIs(g.publicada, False)
        self.assertEqual(g.veces_consultada, 0)
        self.assertEqual(str(g), "Configurar MFA")

    def test_orden_por_actualizacion_desc(self):
        primera = self.crear(titulo="Primera")
        segunda = self.crear(titulo="Segunda")
        # Fechas explícitas: en Windows dos saves seguidos pueden compartir
        # timestamp y el orden quedaría al azar.
        ahora = timezone.now()
        Guia.objects.filter(pk=primera.pk).update(fecha_actualizacion=ahora - timedelta(hours=1))
        Guia.objects.filter(pk=segunda.pk).update(fecha_actualizacion=ahora)
        self.assertEqual(list(Guia.objects.all()), [segunda, primera])
