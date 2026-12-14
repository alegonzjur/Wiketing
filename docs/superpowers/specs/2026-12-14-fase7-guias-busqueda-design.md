# Fase 7 — Guías (base de conocimiento) + búsqueda unificada

**Fecha:** 2026-12-14 · **Estado:** aprobado (2026-12-14), sin cambios en las decisiones revisables

## Intención

Tener un sitio donde escribir guías propias (procedimientos para resolver
incidencias que se repiten) y un buscador que, con una sola consulta
("MFA"), muestre a la vez los tickets y las guías relacionados.

Usuario: el propio administrador de la plataforma (uso single-user, como el
resto del proyecto). Las guías son apuntes de trabajo, no documentación
publicada para terceros.

**Entregable (roadmap):** escribir una guía, buscar "MFA" y ver tickets y
guías relacionados en la misma pantalla.

## Objetivos

- CRUD de guías en Markdown, con estado borrador/publicada.
- Contador `veces_consultada` que sube solo al abrir la guía.
- Endpoint único `GET /api/buscar/?q=` → `{tickets, guias}` ordenados por relevancia.
- Pantallas en React: listado de guías, detalle, formulario y buscador.

## No objetivos

- Búsqueda semántica / embeddings (Fase 10; el contrato del endpoint no cambiará).
- Enlaces directos guía ↔ ticket: de momento solo comparten `Categoria`.
- Permisos por rol o guías privadas por usuario: todo usuario autenticado ve y edita todo, igual que los tickets.
- Ignorar tildes en la búsqueda (`unaccent`): requiere `CREATE EXTENSION`, que puede necesitar privilegios de superusuario en el Postgres del servidor.
- Resaltado de coincidencias (`SearchHeadline`).
- Imágenes o adjuntos en las guías.

## Anti-objetivos (sería un fracaso aunque funcione)

- Una migración que toque o reescriba tablas existentes (`tickets_*`): el servidor tiene datos reales.
- Que un borrador aparezca en resultados de búsqueda.
- Que editar una guía infle `veces_consultada`.
- Renderizar HTML arbitrario escrito en el Markdown (XSS).

## Restricciones

- Producción: Windows + Waitress + WhiteNoise sirviendo `frontend/dist`; Postgres sin Docker.
- Postgres siempre (no hay fallback a sqlite); full-text con `config="spanish"`.
- Convenciones existentes: un `ModelViewSet` por recurso registrado en el `DefaultRouter` de `config/urls.py`; serializers separados de lectura/escritura; el autor se asigna en `perform_create` desde `request.user`, nunca del payload; filtros con `django-filter`; paginación global de 20.
- Frontend: React 18 + Vite + Tailwind + Axios (`src/api/client.js`), wrappers por dominio en `src/api/`.

## Enfoques considerados

| | Enfoque | Compromiso |
|---|---|---|
| **A (elegido)** | `SearchVector` calculado en cada consulta, con pesos (título A, cuerpo B) y `SearchRank` | Sin columnas ni índices nuevos; migración solo crea `guias_guia`. Recalcula en cada búsqueda: irrelevante al volumen actual (cientos/miles). |
| B | `SearchVectorField` guardado + índice GIN | Escala a decenas de miles, pero exige mantener la columna (trigger/signal) y alterar `tickets_ticket`, que tiene datos reales. |
| C | `icontains` | Lo más simple, pero sin plurales/variantes ni ranking. No cumple el roadmap. |

Elegido **A** por el usuario. Si el volumen crece, se pasa a B sin cambiar el contrato de `/api/buscar/`.

## Diseño

### Modelo `guias.Guia`

| Campo | Tipo | Notas |
|---|---|---|
| `titulo` | `CharField(200)` | |
| `contenido` | `TextField(blank=True)` | Markdown |
| `categoria` | FK `categorias.Categoria`, `PROTECT`, `related_name="guias"` | misma taxonomía que los tickets |
| `autor` | FK `AUTH_USER_MODEL`, `PROTECT`, `related_name="guias"` | asignado en `perform_create` |
| `publicada` | `BooleanField(default=False)` | nace como borrador |
| `veces_consultada` | `PositiveIntegerField(default=0)` | solo lectura en la API |
| `fecha_creacion` / `fecha_actualizacion` | `auto_now_add` / `auto_now` | |

`Meta.ordering = ["-fecha_actualizacion"]`. Registrada en el admin con
`list_display` (titulo, categoria, publicada, veces_consultada,
fecha_actualizacion) y `list_filter` (publicada, categoria).

### API de guías — `GuiaViewSet` en `/api/guias/`

- Lectura: `GuiaListSerializer` (sin `contenido`) y `GuiaDetailSerializer` (con `contenido`), ambos con `categoria` y `autor` anidados (reutilizan `CategoriaSerializer` y `UsuarioResumenSerializer`).
- Escritura: `GuiaWriteSerializer` con `titulo`, `contenido`, `categoria` (ID), `publicada`.
- Filtros: `categoria`, `publicada`. `search_fields = ["titulo"]` para el filtro rápido del listado.
- **Contador:** `retrieve` incrementa `veces_consultada` con `F("veces_consultada") + 1` (atómico) solo si la guía está publicada y la petición **no** lleva `?edicion=1`. El formulario de edición carga la guía con `?edicion=1`. La respuesta devuelve el valor ya incrementado.

### Búsqueda — `busqueda.views.BuscarView` en `GET /api/buscar/?q=`

- `q` vacío o solo espacios → `{"tickets": [], "guias": []}` con 200.
- `SearchQuery(q, config="spanish", search_type="websearch")`: admite frases entre comillas y `-exclusión`, y no falla con texto libre.
- Tickets: vector `titulo` (peso A) + `descripcion` (peso B); **todos los estados**, incluidos resueltos/cerrados (suelen contener la solución).
- Guías: vector `titulo` (A) + `contenido` (B); **solo `publicada=True`**.
- Filtro `rank > 0` (coincidencia `vector @@ query`), orden por `-rank`, máximo 10 por tipo.
- Respuesta:
  ```json
  {
    "tickets": [ ...TicketListSerializer... ],
    "guias":   [ ...GuiaListSerializer... ]
  }
  ```
- Ruta registrada en `config/urls.py` como `path("api/buscar/", ...)`. Queda bajo `api/`, así que la regex del SPA ya la excluye.

### Frontend

- Dependencias: `react-markdown`, `remark-gfm` (tablas y listas de tareas) y `@tailwindcss/typography` (clase `prose`). `react-markdown` no renderiza HTML crudo por defecto: **no** se añade `rehype-raw`.
- `src/api/guias.js` (`listarGuias`, `obtenerGuia(id, {edicion})`, `crearGuia`, `actualizarGuia`) y `src/api/busqueda.js` (`buscar(q)`).
- Rutas nuevas en `App.jsx`, dentro de `RutaProtegida`/`Layout`:
  - `/guias`: listado con filtros por categoría y estado (publicada/borrador) y caja de filtro por título. Los borradores se marcan con una etiqueta.
  - `/guias/nueva` y `/guias/:id/editar`: formulario con título, `CategoriaSelect` (reutilizado), casilla "Publicada" y un textarea con pestañas **Escribir / Vista previa**.
  - `/guias/:id`: Markdown renderizado, categoría, autor, fecha y veces consultada, con botón Editar.
  - `/buscar?q=`: caja de búsqueda y dos columnas, Tickets y Guías, con el estado de cada ticket y la categoría de cada guía. La `q` va en la URL para poder recargar o compartir la búsqueda.
- `Layout.jsx`: enlace "Guías" en la navegación y una caja de búsqueda compacta que navega a `/buscar?q=…`.

Boceto de `/buscar`:

```
[ Buscar: MFA                         ] [Buscar]

Tickets (3)                         Guías (2)
#41 Usuario sin MFA tras cambio…    Configurar MFA en cuentas nuevas
    En progreso · Cuentas               Cuentas · 12 consultas
#17 MFA no llega el SMS             Reset de MFA por pérdida de móvil
    Resuelto · Cuentas                  Cuentas · 3 consultas
```

### Pruebas (backend, Django `TestCase` sobre Postgres)

- `guias/tests.py`: al crear, el autor viene de `request.user` aunque el payload traiga otro; `retrieve` de una publicada incrementa el contador; con `?edicion=1` no lo incrementa; un borrador no lo incrementa.
- `busqueda/tests.py`: `q` vacío devuelve listas vacías; los borradores no aparecen; la raíz española funciona ("contraseñas" encuentra "contraseña"); una coincidencia en el título queda por delante de una solo en el cuerpo; tickets resueltos incluidos; requiere autenticación (401).

### Documentación

- README: quitar "(vacío, Fase 7)" del árbol y añadir `/api/guias/` y `/api/buscar/` a la tabla de endpoints.

## Despliegue

1. `pip install` (no hay dependencias nuevas de backend) → `python manage.py migrate`: solo crea `guias_guia`.
2. `npm install` + `npm run build` (dependencias nuevas de frontend).
3. Reiniciar el servicio NSSM.

## Decisiones tomadas por el diseño (revisables)

- Los tickets se buscan por título y descripción, **no por comentarios** (evita joins con duplicados; se puede añadir después con `StringAgg`).
- 10 resultados por tipo, sin paginación en la búsqueda.
- Búsqueda sensible a tildes (sin `unaccent`).
- El contador se excluye en edición mediante `?edicion=1`.
- Editor: textarea + vista previa, sin `@uiw/react-md-editor`.
- Caja de búsqueda también en la barra de navegación.

## A criterio de quien lo construya

Estilos concretos de Tailwind, textos de la interfaz, estructura interna de
los componentes y nombres de los tests.
