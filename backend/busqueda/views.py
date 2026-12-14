from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector
from rest_framework.response import Response
from rest_framework.views import APIView

from guias.models import Guia
from guias.serializers import GuiaListSerializer
from tickets.models import Ticket
from tickets.serializers import TicketListSerializer

LIMITE_RESULTADOS = 10
CONFIG = "spanish"


def _buscar(queryset, campo_cuerpo, query):
    """Ordena por relevancia; el título (peso A) cuenta más que el cuerpo (B).

    El vector se calcula en cada consulta (enfoque A del diseño): sin columnas
    ni índices extra. Si el volumen crece, se cambia por un SearchVectorField
    con índice GIN sin tocar el contrato del endpoint.
    """
    vector = (
        SearchVector("titulo", weight="A", config=CONFIG)
        + SearchVector(campo_cuerpo, weight="B", config=CONFIG)
    )
    return (
        queryset.annotate(rank=SearchRank(vector, query))
        .filter(rank__gt=0)
        .order_by("-rank", "-pk")[:LIMITE_RESULTADOS]
    )


class BuscarView(APIView):
    """GET /api/buscar/?q= → {"tickets": [...], "guias": [...]}.

    Tickets en cualquier estado (los resueltos suelen contener la solución);
    guías solo publicadas: los borradores no se buscan.
    """

    def get(self, request):
        q = request.query_params.get("q", "").strip()
        if not q:
            return Response({"tickets": [], "guias": []})

        # websearch: admite "frases" y -exclusiones, y nunca lanza error de
        # sintaxis con texto libre (a diferencia de search_type="raw").
        query = SearchQuery(q, config=CONFIG, search_type="websearch")

        tickets = _buscar(
            Ticket.objects.select_related("categoria", "creado_por", "asignado_a"),
            "descripcion", query,
        )
        guias = _buscar(
            Guia.objects.filter(publicada=True).select_related("categoria", "autor"),
            "contenido", query,
        )
        return Response({
            "tickets": TicketListSerializer(tickets, many=True).data,
            "guias": GuiaListSerializer(guias, many=True).data,
        })
