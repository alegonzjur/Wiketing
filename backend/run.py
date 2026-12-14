"""
Punto de entrada de producción (Windows): arranca Django con Waitress.

Gunicorn no funciona en Windows, así que el servicio de NSSM ejecuta este fichero:

    python run.py

Por defecto escucha solo en 127.0.0.1:8001 y sirve API, admin y frontend.

Variables de entorno opcionales:
    WAITRESS_HOST         (por defecto 127.0.0.1; 0.0.0.0 para abrir a la red)
    WAITRESS_PORT         (por defecto 8001)
    WAITRESS_TRUST_PROXY  (1 solo si hay un proxy HTTPS delante, p. ej. Nginx)
    WAITRESS_PROXY_IP     (IP de ese proxy; por defecto 127.0.0.1)
"""
import os

from waitress import serve

from config.wsgi import application
from django.conf import settings

HOST = os.environ.get("WAITRESS_HOST", "127.0.0.1")
PORT = int(os.environ.get("WAITRESS_PORT", "8001"))
TRUST_PROXY = os.environ.get("WAITRESS_TRUST_PROXY", "").strip().lower() in {"1", "true", "yes", "si", "sí"}
PROXY_IP = os.environ.get("WAITRESS_PROXY_IP", "127.0.0.1")

if __name__ == "__main__":
    opciones = {}
    if TRUST_PROXY:
        # El proxy habla con Waitress por HTTP plano y avisa del HTTPS original con
        # X-Forwarded-Proto. Waitress, por defecto, DESCARTA esa cabecera: sin esto,
        # Django cree que la petición es http y el login del admin falla con
        # "Origin checking failed". Solo se confía en ese proxy y en esa cabecera.
        opciones = {
            "trusted_proxy": PROXY_IP,
            "trusted_proxy_headers": {"x-forwarded-proto"},
            "clear_untrusted_proxy_headers": True,
        }

    print(
        f"Wiketing en http://{HOST}:{PORT}  "
        f"(DEBUG={settings.DEBUG}, proxy de confianza={PROXY_IP if TRUST_PROXY else 'ninguno'})",
        flush=True,
    )
    if settings.DEBUG and HOST not in {"127.0.0.1", "localhost"}:
        print("AVISO: DEBUG está activo y el servidor escucha fuera de localhost.", flush=True)

    serve(application, host=HOST, port=PORT, **opciones)
