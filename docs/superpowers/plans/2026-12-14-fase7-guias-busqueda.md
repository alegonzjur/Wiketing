# Fase 7 — Guías + búsqueda unificada · Plan de implementación

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Añadir un apartado de guías en Markdown (borrador/publicada, contador de consultas) y un buscador `/api/buscar/?q=` que devuelve tickets y guías por relevancia, con sus pantallas en React.

**Architecture:** App Django `guias` con modelo `Guia` y un `ModelViewSet` registrado en el router existente. App `busqueda` con una `APIView` que usa full-text de Postgres (`SearchVector` calculado por consulta, enfoque A) sobre `Ticket` y `Guia`. Frontend: wrappers Axios en `src/api/`, páginas en `src/pages/`, rutas en `App.jsx`.

**Tech Stack:** Django 5 + DRF + django-filter + PostgreSQL (`config="spanish"`) · React 18 + Vite + Tailwind 3 + react-router 6 + react-markdown + remark-gfm + @tailwindcss/typography.

**Spec:** `docs/superpowers/specs/2026-12-14-fase7-guias-busqueda-design.md`

## Global Constraints

- **Commits: los hace el usuario.** Los pasos "Commit" proponen el mensaje; el ejecutor **no** ejecuta `git commit`. Se deja el árbol listo y se para a que el usuario commitee.
- Mensajes de commit en español, Conventional Commits (`feat(guias): …`), título en imperativo.
- La migración solo puede **crear** `guias_guia`; no se toca ninguna tabla existente.
- Los borradores (`publicada=False`) nunca aparecen en `/api/buscar/`.
- `veces_consultada` solo sube en `retrieve` de una guía publicada sin `?edicion=1`, con `F()` atómico.
- El autor se asigna desde `request.user` en `perform_create`, nunca desde el payload.
- No se renderiza HTML crudo del Markdown: no usar `rehype-raw` ni `dangerouslySetInnerHTML`.
- Búsqueda: `SearchQuery(q, config="spanish", search_type="websearch")`; pesos título A, cuerpo B; máximo 10 por tipo; orden `-rank`.
- Tests: `cd backend && python manage.py test <app>`. Requieren Postgres con `DATABASE_URL` válido en `backend/.env` y que el usuario de BD pueda crear la base de test (`CREATEDB`).

## Review Focus

1. **`q` con sintaxis rara** (`"`, `-`, `'`, `&|!`, solo signos): `websearch` no debe lanzar error; respuesta 200 (con o sin resultados). → test en Task 3.
2. **Payload que intenta fijar `veces_consultada` o `autor`** en POST/PATCH: se ignoran. → test en Task 2.
3. **Despublicar una guía** que ya salía en búsqueda: deja de salir al instante (no hay índice cacheado). → test en Task 3.
4. **Markdown con `<script>` o `<img onerror>`**: se muestra como texto, no se ejecuta. → comprobación manual en Task 4.
5. **Abrir `/buscar` sin `q`** o recargar con `?q=` en la URL: sin `q` no llama a la API; con `q` busca al cargar. → comprobación manual en Task 5.

---

### Task 1: Modelo `Guia`, migración y admin

**Files:**
- Modify: `backend/guias/models.py`, `backend/guias/admin.py`
- Create: `backend/guias/migrations/0001_initial.py` (generada)
- Test: `backend/guias/tests.py`

**Interfaces:**
- Produces: `guias.models.Guia` con campos `titulo` (CharField 200), `contenido` (TextField, blank), `categoria` (FK `categorias.Categoria`, PROTECT, `related_name="guias"`), `autor` (FK `AUTH_USER_MODEL`, PROTECT, `related_name="guias"`), `publicada` (Bool, default False), `veces_consultada` (PositiveInteger, default 0), `fecha_creacion` (auto_now_add), `fecha_actualizacion` (auto_now). `Meta.ordering = ["-fecha_actualizacion"]`, verbose_name "Guía"/"Guías". `__str__` → `titulo`.

- [ ] **Step 1: Test que falla** — `GuiaModeloTests.test_nace_como_borrador_sin_consultas`: crear guía con título, categoría y autor → `publicada is False`, `veces_consultada == 0`, `str(g) == titulo`. `test_orden_por_actualizacion_desc`: dos guías, la segunda guardada después sale primera en `Guia.objects.all()`.
- [ ] **Step 2:** `python manage.py test guias` → FAIL (ImportError `Guia`).
- [ ] **Step 3:** Implementar el modelo; registrar en admin con `list_display = ("titulo", "categoria", "publicada", "veces_consultada", "fecha_actualizacion")`, `list_filter = ("publicada", "categoria")`, `search_fields = ("titulo",)`, `readonly_fields = ("veces_consultada",)`.
- [ ] **Step 4:** `python manage.py makemigrations guias` → crea `0001_initial.py`. `python manage.py sqlmigrate guias 0001` → solo `CREATE TABLE "guias_guia"` + índices/FK de esa tabla.
- [ ] **Step 5:** `python manage.py test guias` → PASS.
- [ ] **Step 6: Commit (usuario)** — `feat(guias): añade el modelo Guia con estado borrador/publicada`

### Task 2: API de guías `/api/guias/`

**Files:**
- Create: `backend/guias/serializers.py`, `backend/guias/views.py` (reemplaza el stub)
- Modify: `backend/config/urls.py` (registrar en el router)
- Test: `backend/guias/tests.py`

**Interfaces:**
- Consumes: `Guia` (Task 1); `categorias.serializers.CategoriaSerializer`; `tickets.serializers.UsuarioResumenSerializer`.
- Produces:
  - `GuiaListSerializer` → campos `id, titulo, categoria{…}, autor{…}, publicada, veces_consultada, fecha_creacion, fecha_actualizacion` (sin `contenido`).
  - `GuiaDetailSerializer` → los anteriores + `contenido`.
  - `GuiaWriteSerializer` → `id, titulo, contenido, categoria (id), publicada`; `id` read-only.
  - `GuiaViewSet` en `router.register("guias", GuiaViewSet, basename="guia")`; `filterset_fields = ["categoria", "publicada"]`; `search_fields = ["titulo"]`; `select_related("categoria", "autor")`.
  - Respuesta de create/update: la de `GuiaWriteSerializer` (mismo patrón que tickets).

- [ ] **Step 1: Tests que fallan** (`GuiaApiTests`, cliente `APIClient` con `force_authenticate`):
  - `test_crear_asigna_autor_del_token`: POST con `autor` de otro usuario y `veces_consultada: 99` → 201; en BD `autor == request.user`, `veces_consultada == 0`, `publicada is False`.
  - `test_patch_ignora_veces_consultada`: PATCH `{"veces_consultada": 50, "titulo": "Nuevo"}` → título cambia, contador sigue igual.
  - `test_abrir_publicada_incrementa`: GET detalle de publicada dos veces → respuestas con `veces_consultada` 1 y 2.
  - `test_abrir_en_edicion_no_incrementa`: GET `?edicion=1` → contador 0 en respuesta y BD.
  - `test_abrir_borrador_no_incrementa`: GET de borrador → contador 0.
  - `test_listado_sin_contenido_y_filtra_publicada`: `?publicada=true` solo devuelve publicadas; los items no tienen clave `contenido`; respuesta paginada (`results`).
  - `test_requiere_autenticacion`: sin credenciales → 401.
- [ ] **Step 2:** `python manage.py test guias` → FAIL (404 en `/api/guias/`).
- [ ] **Step 3:** Implementar serializers y viewset. `get_serializer_class` como `TicketViewSet`. `perform_create` → `serializer.save(autor=self.request.user)`. `retrieve`: si `instance.publicada` y `request.query_params.get("edicion") != "1"` → `Guia.objects.filter(pk=instance.pk).update(veces_consultada=F("veces_consultada") + 1)` y `instance.refresh_from_db(fields=["veces_consultada"])`; luego serializar.
- [ ] **Step 4:** `python manage.py test guias` → PASS. `python manage.py test` → todo PASS (incluye tickets).
- [ ] **Step 5: Commit (usuario)** — `feat(guias): expone la API de guías con contador de consultas`

### Task 3: Búsqueda unificada `/api/buscar/`

**Files:**
- Modify: `backend/busqueda/views.py` (reemplaza el stub), `backend/config/urls.py`
- Test: `backend/busqueda/tests.py`

**Interfaces:**
- Consumes: `Ticket`, `TicketListSerializer` (tickets); `Guia`, `GuiaListSerializer` (Task 2).
- Produces: `BuscarView(APIView)` en `path("api/buscar/", BuscarView.as_view(), name="buscar")`, antes del `re_path` del SPA. `GET ?q=` → `{"tickets": [...TicketListSerializer], "guias": [...GuiaListSerializer]}`. Constante de módulo `LIMITE_RESULTADOS = 10`.

- [ ] **Step 1: Tests que fallan** (`BuscarTests`, autenticado):
  - `test_q_vacio_devuelve_listas_vacias`: `?q=` y `?q=%20%20` y sin `q` → 200 `{"tickets": [], "guias": []}`.
  - `test_encuentra_tickets_y_guias`: ticket "Usuario sin MFA" + guía publicada "Configurar MFA" → `?q=MFA` devuelve ambos (por `id`).
  - `test_excluye_borradores`: guía borrador con "MFA" → no aparece.
  - `test_despublicar_la_quita_de_resultados`: guía publicada aparece; PATCH `publicada=false` vía API; nueva búsqueda → no aparece.
  - `test_raiz_espanola`: guía con contenido "restablecer la contraseña" → `?q=contraseñas` la encuentra.
  - `test_titulo_pesa_mas_que_cuerpo`: guía A con "impresora" en título, guía B solo en contenido → A va antes que B.
  - `test_incluye_tickets_resueltos_y_cerrados`: tickets en `resuelto` y `cerrado` con el término → aparecen.
  - `test_limite_diez_por_tipo`: 12 tickets con el término → `len(tickets) == 10`.
  - `test_sintaxis_rara_no_falla`: para `q` en `['"', '-', "o'brien", '&|!', '"MFA" -sms', '((']` → status 200.
  - `test_requiere_autenticacion`: sin credenciales → 401.
- [ ] **Step 2:** `python manage.py test busqueda` → FAIL (404).
- [ ] **Step 3:** Implementar `BuscarView.get`. `q = request.query_params.get("q", "").strip()`; vacío → listas vacías. Por modelo: `vector = SearchVector("titulo", weight="A", config="spanish") + SearchVector(<cuerpo>, weight="B", config="spanish")`; `qs.annotate(rank=SearchRank(vector, query)).filter(rank__gt=0).order_by("-rank")[:LIMITE_RESULTADOS]`. Cuerpo: `descripcion` (Ticket), `contenido` (Guia). Guías filtradas por `publicada=True`. Mismos `select_related` que los viewsets. Si el filtro `rank__gt=0` no cumple `test_raiz_espanola`, usar `.annotate(vec=vector).filter(vec=query)` además del rank.
- [ ] **Step 4:** `python manage.py test busqueda` → PASS. `python manage.py test` → todo PASS.
- [ ] **Step 5: Commit (usuario)** — `feat(busqueda): añade el endpoint de búsqueda unificada de tickets y guías`

### Task 4: Frontend de guías (listado, detalle, formulario)

**Files:**
- Modify: `frontend/package.json` (vía `npm install`), `frontend/tailwind.config.js` (plugin typography), `frontend/src/App.jsx`, `frontend/src/components/Layout.jsx` (enlace "Guías")
- Create: `frontend/src/api/guias.js`, `frontend/src/pages/GuiaList.jsx`, `frontend/src/pages/GuiaDetail.jsx`, `frontend/src/pages/GuiaForm.jsx`, `frontend/src/components/Markdown.jsx`

**Interfaces:**
- Consumes: API de Task 2; `CategoriaSelect` existente (`value`, `onChange(id)`).
- Produces:
  - `src/api/guias.js`: `listarGuias(params)`, `obtenerGuia(id, { edicion = false } = {})` (añade `params: { edicion: 1 }` si `edicion`), `crearGuia(datos)`, `actualizarGuia(id, datos)` (PATCH). Todas devuelven la promesa de Axios.
  - `<Markdown texto={string} />`: `ReactMarkdown` con `remarkPlugins={[remarkGfm]}` dentro de `<div className="prose max-w-none">`. Lo usan el detalle y la vista previa del formulario.
  - Rutas: `/guias`, `/guias/nueva`, `/guias/:id`, `/guias/:id/editar` (dentro de `RutaProtegida` > `Layout`, en ese orden: `nueva` antes de `:id`).

- [ ] **Step 1:** `cd frontend && npm install react-markdown remark-gfm && npm install -D @tailwindcss/typography`; añadir `require`/import del plugin en `tailwind.config.js` (`plugins: [typography]`).
- [ ] **Step 2:** Implementar `api/guias.js` y `Markdown.jsx`.
- [ ] **Step 3:** `GuiaList`: tabla/lista paginada como `TicketList` (filtros en la URL con `useSearchParams`: `categoria`, `publicada` = `""|"true"|"false"`, `search`), etiqueta "Borrador" en las no publicadas, botón "Nueva guía".
- [ ] **Step 4:** `GuiaDetail`: carga con `obtenerGuia(id)`; muestra título, categoría, autor, `fecha_actualizacion`, `veces_consultada`, contenido con `<Markdown>`, botón "Editar" → `/guias/:id/editar`.
- [ ] **Step 5:** `GuiaForm` (crear y editar como `TicketForm`): en edición carga con `obtenerGuia(id, { edicion: true })`; campos título, `CategoriaSelect`, casilla "Publicada", textarea con pestañas "Escribir" / "Vista previa" (`<Markdown>`). Al guardar navega a `/guias/:id`. Errores 400 se muestran por campo.
- [ ] **Step 6:** Rutas en `App.jsx` y enlace "Guías" en `Layout.jsx` (`claseEnlace('/guias')`).
- [ ] **Step 7:** `npm run build` → sin errores.
- [ ] **Step 8: Comprobación manual** (`npm run dev` + backend): crear borrador → aparece con etiqueta; publicar; abrir detalle dos veces → contador sube 2; entrar en Editar → contador no sube. Guardar una guía con `<script>alert(1)</script>` y `<img src=x onerror=alert(1)>` → se ven como texto, sin alertas. Una tabla Markdown se renderiza como tabla.
- [ ] **Step 9: Commit (usuario)** — `feat(frontend): añade las pantallas de guías con editor Markdown`

### Task 5: Frontend de búsqueda

**Files:**
- Create: `frontend/src/api/busqueda.js`, `frontend/src/pages/Buscar.jsx`
- Modify: `frontend/src/App.jsx` (ruta `/buscar`), `frontend/src/components/Layout.jsx` (caja de búsqueda)

**Interfaces:**
- Consumes: `/api/buscar/` (Task 3); `ESTADOS` de `src/constants/tickets.js` para la etiqueta de estado.
- Produces: `buscar(q)` → `client.get('/buscar/', { params: { q } })`. Ruta `/buscar` que lee `q` de `useSearchParams`.

- [ ] **Step 1:** `Buscar.jsx`: input inicializado con `q` de la URL; al enviar hace `setSearchParams({ q })`. Efecto sobre `q`: si está vacío no llama a la API y no muestra resultados; si no, llama a `buscar(q)`. Dos columnas "Tickets (n)" y "Guías (n)" como el boceto del spec: ticket → `#id título` + estado (etiqueta de `ESTADOS`) · categoría, enlace a `/tickets/:id`; guía → título + categoría · `n consultas`, enlace a `/guias/:id`. Mensaje "Sin resultados" por columna vacía.
- [ ] **Step 2:** `Layout.jsx`: formulario compacto en la barra (input + submit con Enter) que navega a `/buscar?q=<texto>`; no navega si está vacío.
- [ ] **Step 3:** Ruta `/buscar` en `App.jsx`. `npm run build` → sin errores.
- [ ] **Step 4: Comprobación manual:** buscar "MFA" desde la barra → `/buscar?q=MFA` con ticket y guía relacionados (entregable del roadmap). Recargar la página → repite la búsqueda. Abrir `/buscar` sin `q` → sin petición en la pestaña Red. Buscar `"MFA" -sms` y `((` → sin pantalla de error.
- [ ] **Step 5: Commit (usuario)** — `feat(frontend): añade la pantalla de búsqueda unificada`

### Task 6: Documentación y verificación final

**Files:**
- Modify: `README.md`, `docs/roadmap.md`

- [ ] **Step 1:** README: en el árbol, `guias/` y `busqueda/` sin "(vacío, Fase 7)" con una línea de qué contienen; `pages/` lista las páginas nuevas; tabla de endpoints con `/api/guias/` (GET, POST, GET/PATCH/PUT/DELETE detalle; `?edicion=1` no cuenta consulta) y `/api/buscar/?q=` (GET, `{tickets, guias}`, máx. 10 por tipo, sin borradores).
- [ ] **Step 2:** Roadmap: marcar la Fase 7 como completada, como las fases anteriores si tienen marca; si no, añadir `**Estado:** completada (2026-12)` bajo el título.
- [ ] **Step 3:** `cd backend && python manage.py test` → todo PASS; `python manage.py makemigrations --check --dry-run` → "No changes detected"; `cd ../frontend && npm run build` → OK.
- [ ] **Step 4: Commit (usuario)** — `docs: documenta la Fase 7 (guías y búsqueda)`

**Despliegue en el servidor (lo hace el usuario):** `git pull` → `python manage.py migrate` (solo crea `guias_guia`) → `npm install && npm run build` → reiniciar el servicio NSSM.
