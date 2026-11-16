"""Validadores de entrada para el módulo de comidas autorizadas de la API."""
from datetime import datetime


def validar_filtros_comidas_autorizadas(args, exigir_filtro=True):
    """Valida los filtros de consulta de comidas autorizadas.

    Devuelve ``(datos, errores)``. Si ``exigir_filtro`` es True y no llega
    ningún filtro, devuelve un error (evita traer todo el sistema).
    """
    datos, errores = {}, {}

    fecha = (args.get("fecha") or "").strip()
    if fecha:
        try:
            datos["fecha"] = datetime.strptime(fecha, "%Y-%m-%d").date()
        except ValueError:
            errores["fecha"] = "Formato inválido, usar AAAA-MM-DD."

    for campo in ("fecha_inicio", "fecha_fin"):
        valor = (args.get(campo) or "").strip()
        if valor:
            try:
                datos[campo] = datetime.strptime(valor, "%Y-%m-%d").date()
            except ValueError:
                errores[campo] = "Formato inválido, usar AAAA-MM-DD."

    dni = (args.get("dni") or "").strip()
    if dni:
        if not dni.isdigit() or len(dni) > 10:
            errores["dni"] = "El DNI debe contener solo números."
        else:
            datos["dni"] = dni

    nombre = (args.get("nombre") or "").strip()
    if nombre:
        if len(nombre) > 80:
            errores["nombre"] = "Texto demasiado largo."
        else:
            datos["nombre"] = nombre

    for campo in ("sector_id", "tipo_comida_id", "tipo_menu_id"):
        valor = (args.get(campo) or "").strip()
        if valor:
            if not valor.isdigit():
                errores[campo] = "Debe ser un número entero."
            else:
                datos[campo] = int(valor)

    if exigir_filtro and not datos and not errores:
        errores["filtros"] = "Indicá al menos un filtro."
    if (
        datos.get("fecha_inicio")
        and datos.get("fecha_fin")
        and datos["fecha_inicio"] > datos["fecha_fin"]
    ):
        errores["fecha_fin"] = "No puede ser anterior a fecha_inicio."
    return datos, errores


def validar_fecha_opcional(args):
    """Valida el parámetro ``fecha``; por defecto usa la fecha de hoy."""
    texto = (args.get("fecha") or "").strip()
    if not texto:
        from app.utils.business_time import fecha_actual_del_negocio

        return fecha_actual_del_negocio(), {}
    try:
        return datetime.strptime(texto, "%Y-%m-%d").date(), {}
    except ValueError:
        return None, {"fecha": "Formato inválido, usar AAAA-MM-DD."}
