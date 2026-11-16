"""Validadores compartidos para exportaciones de la API."""


def validar_exportacion_csv(args, usuario):
    """Valida formato, rol y rango de fechas de una exportación CSV.

    Returns:
        Tupla ``(es_csv, codigo_error, mensaje_error)``.
    """
    formato = (args.get("formato") or "").strip().lower()
    if formato not in {"", "csv"}:
        return False, 400, "El formato debe ser csv."
    if formato != "csv":
        return False, None, None
    if usuario.rol.nombre != "Servicio de Alimentacion":
        return True, 403, "La exportación CSV está reservada a Servicio de Alimentacion."
    if not (args.get("fecha_inicio") or "").strip() or not (
        args.get("fecha_fin") or ""
    ).strip():
        return True, 400, "fecha_inicio y fecha_fin son obligatorias para CSV."
    return True, None, None
