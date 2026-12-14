from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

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


class GuiaApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.usuario = Usuario.objects.create_user(username="autor", password="x")
        cls.otro = Usuario.objects.create_user(username="otro", password="x")
        cls.categoria = Categoria.objects.create(nombre="Cuentas")

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(self.usuario)

    def crear(self, **kwargs):
        datos = dict(titulo="Guía", categoria=self.categoria, autor=self.usuario)
        datos.update(kwargs)
        return Guia.objects.create(**datos)

    def test_crear_asigna_autor_del_token(self):
        r = self.client.post("/api/guias/", {
            "titulo": "Configurar MFA",
            "contenido": "Pasos",
            "categoria": self.categoria.pk,
            "autor": self.otro.pk,
            "veces_consultada": 99,
        }, format="json")
        self.assertEqual(r.status_code, 201)
        g = Guia.objects.get(pk=r.data["id"])
        self.assertEqual(g.autor, self.usuario)
        self.assertEqual(g.veces_consultada, 0)
        self.assertIs(g.publicada, False)

    def test_patch_ignora_veces_consultada(self):
        g = self.crear(veces_consultada=3)
        r = self.client.patch(f"/api/guias/{g.pk}/", {"veces_consultada": 50, "titulo": "Nuevo"}, format="json")
        self.assertEqual(r.status_code, 200)
        g.refresh_from_db()
        self.assertEqual(g.titulo, "Nuevo")
        self.assertEqual(g.veces_consultada, 3)

    def test_abrir_publicada_incrementa(self):
        g = self.crear(publicada=True)
        self.assertEqual(self.client.get(f"/api/guias/{g.pk}/").data["veces_consultada"], 1)
        self.assertEqual(self.client.get(f"/api/guias/{g.pk}/").data["veces_consultada"], 2)

    def test_abrir_en_edicion_no_incrementa(self):
        g = self.crear(publicada=True)
        r = self.client.get(f"/api/guias/{g.pk}/?edicion=1")
        self.assertEqual(r.data["veces_consultada"], 0)
        g.refresh_from_db()
        self.assertEqual(g.veces_consultada, 0)

    def test_abrir_borrador_no_incrementa(self):
        g = self.crear(publicada=False)
        r = self.client.get(f"/api/guias/{g.pk}/")
        self.assertEqual(r.data["veces_consultada"], 0)
        g.refresh_from_db()
        self.assertEqual(g.veces_consultada, 0)

    def test_detalle_incluye_contenido(self):
        g = self.crear(contenido="# Hola")
        self.assertEqual(self.client.get(f"/api/guias/{g.pk}/").data["contenido"], "# Hola")

    def test_listado_sin_contenido_y_filtra_publicada(self):
        pub = self.crear(titulo="Pública", publicada=True)
        self.crear(titulo="Borrador", publicada=False)
        r = self.client.get("/api/guias/?publicada=true")
        self.assertEqual(r.status_code, 200)
        self.assertEqual([g["id"] for g in r.data["results"]], [pub.pk])
        self.assertNotIn("contenido", r.data["results"][0])

    def test_requiere_autenticacion(self):
        self.assertEqual(APIClient().get("/api/guias/").status_code, 401)
