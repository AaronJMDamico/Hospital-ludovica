"""Vista web de resúmenes (/resumenes/).

Renderiza en el servidor, llamando al mismo servicio que usa la API: así
la pantalla y el JSON nunca pueden mostrar números distintos, y no hace
falta JavaScript para la tabla.
"""
from flask import Blueprint, abort, g, render_template, request

from app.services.summaries import (
    METRICAS,
    PERMISO_RESUMEN,
    ResumenError,
    ResumenPermisoError,
    obtener_resumen,
    opciones_filtros,
    puede_ver_resumenes,
    tipos_disponibles,
)
from app.utils.decorators import permission_required

# El nombre "summaries" hace que el sidebar marque el botón como activo
# (comprueba ``request.endpoint.startswith('summaries.')``).
bp = Blueprint("summaries", __name__, url_prefix="/resumenes")

TITULOS = {
    "pedidos": "Pedidos",
    "autorizaciones": "Autorizaciones",
    "entregas": "Entregas",
}
ETIQUETAS_GRUPO = {
    "dia": "Día", "semana": "Semana (inicio)", "mes": "Mes (inicio)",
    "sector": "Sector", "comida": "Comida", "tipo_menu": "Tipo de menú",
}


@bp.app_context_processor
def inyectar_acceso_resumenes():
    """Expone ``puede_ver_resumenes`` a TODAS las plantillas.

    El sidebar está en el layout y se renderiza en cada pantalla, no solo en
    las de este blueprint; por eso se usa ``app_context_processor`` (global)
    y no ``context_processor`` (solo este blueprint). Así el sidebar no
    depende de cómo cada vista pase el usuario a la plantilla.
    """

    return {"puede_ver_resumenes": puede_ver_resumenes(g.get("current_user"))}


@bp.get("/")
@permission_required(PERMISO_RESUMEN)
def index():
    """Pantalla de resúmenes con pestañas y filtros.

    Parámetro extra ``tipo`` elige la pestaña. Si no se envía (o no está
    permitida para el usuario) se usa la primera que sí puede ver; así un
    Jefe de Servicio, que solo tiene "Pedidos", entra directo a esa.
    """
    actor = g.current_user
    if not puede_ver_resumenes(actor):
        abort(403)

    disponibles = tipos_disponibles(actor)
    tipo = request.args.get("tipo")
    if tipo not in disponibles:
        tipo = disponibles[0]

    resumen, error = None, None
    try:
        resumen = obtener_resumen(actor, tipo, request.args)
    except (ResumenError, ResumenPermisoError) as exc:
        # Los errores de validación se muestran dentro de la página, junto
        # al formulario, en vez de una página de error genérica.
        error = str(exc)

    return render_template(
        "summaries/index.html",
        tipo=tipo,
        disponibles=disponibles,
        titulos=TITULOS,
        etiquetas_grupo=ETIQUETAS_GRUPO,
        columnas=METRICAS[tipo],
        resumen=resumen,
        error=error,
        opciones=opciones_filtros(actor),
        args=request.args,
    )
