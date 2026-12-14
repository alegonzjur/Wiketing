from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from categorias.models import Categoria
from guias.models import Guia
from tickets.models import Ticket

Usuario = get_user_model()
URL = "/api/buscar/"


class BuscarTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.usuario = Usuario.objects.create_user(username="tester", password="x")
        cls.categoria = Categoria.objects.create(nombre="Cuentas")

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(self.usuario)

    def ticket(self, **kwargs):
        datos = dict(titulo="T", categoria=self.categoria, creado_por=self.usuario)
        datos.update(kwargs)
        return Ticket.objects.create(**datos)

    def guia(self, **kwargs):
        datos = dict(titulo="G", categoria=self.categoria, autor=self.usuario, publicada=True)
        datos.update(kwargs)
        return Guia.objects.create(**datos)

    def buscar(self, q):
        r = self.client.get(URL, {"q": q})
        self.assertEqual(r.status_code, 200)
        return r.data

    def ids(self, items):
        return [i["id"] for i in items]

    def test_q_vacio_devuelve_listas_vacias(self):
        self.ticket(titulo="Algo")
        for params in ({"q": ""}, {"q": "   "}, {}):
            r = self.client.get(URL, params)
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r.data, {"tickets": [], "guias": []})

    def test_encuentra_tickets_y_guias(self):
        t = self.ticket(titulo="Usuario sin MFA")
        g = self.guia(titulo="Configurar MFA")
        self.ticket(titulo="Impresora atascada")
        datos = self.buscar("MFA")
        self.assertEqual(self.ids(datos["tickets"]), [t.pk])
        self.assertEqual(self.ids(datos["guias"]), [g.pk])

    def test_excluye_borradores(self):
        self.guia(titulo="Configurar MFA", publicada=False)
        self.assertEqual(self.buscar("MFA")["guias"], [])

    def test_despublicar_la_quita_de_resultados(self):
        g = self.guia(titulo="Configurar MFA")
        self.assertEqual(self.ids(self.buscar("MFA")["guias"]), [g.pk])
        r = self.client.patch(f"/api/guias/{g.pk}/", {"publicada": False}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.buscar("MFA")["guias"], [])

    def test_raiz_espanola(self):
        g = self.guia(titulo="Accesos", contenido="Cómo restablecer la contraseña del usuario")
        self.assertEqual(self.ids(self.buscar("contraseñas")["guias"]), [g.pk])

    def test_titulo_pesa_mas_que_cuerpo(self):
        en_cuerpo = self.guia(titulo="Periféricos", contenido="Revisar la impresora de planta")
        en_titulo = self.guia(titulo="Impresora sin conexión", contenido="Revisar el cable")
        self.assertEqual(self.ids(self.buscar("impresora")["guias"]), [en_titulo.pk, en_cuerpo.pk])

    def test_incluye_tickets_resueltos_y_cerrados(self):
        resuelto = self.ticket(titulo="VPN caída", estado=Ticket.Estado.RESUELTO)
        cerrado = self.ticket(titulo="VPN lenta", estado=Ticket.Estado.CERRADO)
        self.assertCountEqual(self.ids(self.buscar("VPN")["tickets"]), [resuelto.pk, cerrado.pk])

    def test_busca_en_descripcion_del_ticket(self):
        t = self.ticket(titulo="Incidencia", descripcion="El token MFA no llega")
        self.assertEqual(self.ids(self.buscar("MFA")["tickets"]), [t.pk])

    def test_limite_diez_por_tipo(self):
        for i in range(12):
            self.ticket(titulo=f"Correo rebotado {i}")
        self.assertEqual(len(self.buscar("correo")["tickets"]), 10)

    def test_sintaxis_rara_no_falla(self):
        self.ticket(titulo="Usuario sin MFA")
        for q in ['"', "-", "o'brien", "&|!", '"MFA" -sms', "((", "a:b", "\\"]:
            with self.subTest(q=q):
                self.buscar(q)

    def test_requiere_autenticacion(self):
        self.assertEqual(APIClient().get(URL, {"q": "MFA"}).status_code, 401)
