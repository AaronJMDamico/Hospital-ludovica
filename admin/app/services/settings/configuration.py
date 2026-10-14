"""Servicio de ajustes del sistema: lectura, valores por defecto y escritura validada."""
from app.database.models import Configuration
from app.extensions import db
from app.services.audit import registrar_operacion
from app.services.users.management import ReglaError

PERMISO_ACTUALIZAR = "configuracion_update"
MAX_ITEMS_POR_PAGINA = 100
MAX_MENSAJE = 255


class AjustesError(ReglaError):
    """Valor inválido o clave desconocida al escribir ajustes."""


class AjustesPermisoError(ReglaError):
    """El usuario no tiene permiso para modificar los ajustes."""


def _validar_items(valor):
    if isinstance(valor, bool) or not isinstance(valor, int):
        raise AjustesError(
            "Los elementos por página deben ser un número entero.")
    if not 1 <= valor <= MAX_ITEMS_POR_PAGINA:
        raise AjustesError(
            f"Los elementos por página deben estar entre 1 y {MAX_ITEMS_POR_PAGINA}."
        )
    return valor


def _validar_mantenimiento(valor):
    if not isinstance(valor, bool):
        raise AjustesError("El modo mantenimiento debe ser verdadero o falso.")
    return valor


def _validar_mensaje(valor):
    if not isinstance(valor, str):
        raise AjustesError("El mensaje de mantenimiento debe ser texto.")
    valor = valor.strip()
    if not valor:
        raise AjustesError("El mensaje de mantenimiento no puede estar vacío.")
    if len(valor) > MAX_MENSAJE:
        raise AjustesError(
            f"El mensaje no puede superar los {MAX_MENSAJE} caracteres."
        )
    return valor


# Única fuente de verdad: clave -> (valor por defecto, validador)
AJUSTES = {
    "items_por_pagina": (25, _validar_items),
    "sitio_en_mantenimiento": (False, _validar_mantenimiento),
    "mensaje_mantenimiento": (
        "El sitio se encuentra en mantenimiento. Intente nuevamente más tarde.",
        _validar_mensaje,
    ),
}
DEFAULTS = {clave: default for clave, (default, _) in AJUSTES.items()}


def obtener_ajustes():
    """Devuelve la fila única de Configuration; falla claro si el seed no corrió."""
    config = Configuration.obtener()
    if config is None:
        raise AjustesError(
            "La configuración no está inicializada. Ejecutar el seed."
        )
    return config


def actualizar_ajustes(actor, **cambios):
    """Valida y guarda ajustes. Solo quien tenga ``configuracion_update``."""
    if actor is None or not actor.has_permission(PERMISO_ACTUALIZAR):
        raise AjustesPermisoError(
            "No tiene permiso para modificar los ajustes.")

    desconocidas = set(cambios) - set(AJUSTES)
    if desconocidas:
        raise AjustesError(
            f"Ajustes desconocidos: {', '.join(sorted(desconocidas))}.")

    # Se valida todo antes de tocar la base: o se aplica todo o nada.
    validados = {c: AJUSTES[c][1](v) for c, v in cambios.items()}

    config = obtener_ajustes()
    diffs = {}
    for clave, nuevo in validados.items():
        anterior = getattr(config, clave)
        if anterior != nuevo:
            diffs[clave] = {"anterior": anterior, "nuevo": nuevo}
            setattr(config, clave, nuevo)

    if not diffs:
        return config

    try:
        registrar_operacion(
            actor.id, "configuracion", config.id, "actualizar", diffs
        )
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
    return config
