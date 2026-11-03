"""Servicio de ajustes del sistema: lectura, valores por defecto y escritura validada."""
from datetime import datetime, time
from functools import partial
import re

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
    """Valida y devuelve la cantidad de elementos por página.

    Args:
        valor: Cantidad que se quiere guardar.

    Returns:
        El entero validado.

    Raises:
        AjustesError: Si el valor no es un entero dentro del rango permitido.
    """
    if isinstance(valor, bool) or not isinstance(valor, int):
        raise AjustesError(
            "Los elementos por página deben ser un número entero.",
            campo="items_por_pagina",
        )
    if not 1 <= valor <= MAX_ITEMS_POR_PAGINA:
        raise AjustesError(
            f"Los elementos por página deben estar entre 1 y {MAX_ITEMS_POR_PAGINA}.",
            campo="items_por_pagina",
        )
    return valor


def _validar_mantenimiento(valor):
    """Valida y devuelve el indicador del modo de mantenimiento.

    Args:
        valor: Indicador recibido del formulario.

    Returns:
        El booleano validado.

    Raises:
        AjustesError: Si el valor no es booleano.
    """
    if not isinstance(valor, bool):
        raise AjustesError(
            "El modo mantenimiento debe ser verdadero o falso.",
            campo="sitio_en_mantenimiento",
        )
    return valor


def _validar_mensaje(valor):
    """Normaliza y valida el mensaje mostrado durante el mantenimiento.

    Args:
        valor: Texto que se quiere guardar.

    Returns:
        El mensaje sin espacios exteriores.

    Raises:
        AjustesError: Si el mensaje no es texto, está vacío o supera el máximo.
    """
    if not isinstance(valor, str):
        raise AjustesError(
            "El mensaje de mantenimiento debe ser texto.",
            campo="mensaje_mantenimiento",
        )
    valor = valor.strip()
    if not valor:
        raise AjustesError(
            "El mensaje de mantenimiento no puede estar vacío.",
            campo="mensaje_mantenimiento",
        )
    if len(valor) > MAX_MENSAJE:
        raise AjustesError(
            f"El mensaje no puede superar los {MAX_MENSAJE} caracteres.",
            campo="mensaje_mantenimiento",
        )
    return valor


def _validar_horario(valor, *, campo, etiqueta):
    """Normaliza una hora HH:MM y devuelve un objeto ``time``.

    Args:
        valor: Hora recibida como texto o como ``datetime.time``.
        campo: Nombre del campo para asociar errores al formulario.
        etiqueta: Nombre legible del parámetro horario.

    Returns:
        La hora validada como ``datetime.time``.

    Raises:
        AjustesError: Si la hora falta o no tiene el formato HH:MM válido.
    """
    if isinstance(valor, time):
        return valor.replace(second=0, microsecond=0)
    if isinstance(valor, str):
        valor = valor.strip()
        if re.fullmatch(r"\d{2}:\d{2}", valor):
            try:
                return datetime.strptime(valor, "%H:%M").time()
            except ValueError:
                pass
    raise AjustesError(
        f"{etiqueta} debe ser una hora válida con formato HH:MM.",
        campo=campo,
    )


def _validar_intervalo(inicio, fin, *, campo_fin, etiqueta):
    """Comprueba que el inicio de una comida preceda estrictamente a su fin.

    Args:
        inicio: Hora inicial validada.
        fin: Hora final validada.
        campo_fin: Campo que recibirá el mensaje si el intervalo no es válido.
        etiqueta: Nombre de la comida que se está validando.

    Returns:
        None.

    Raises:
        AjustesError: Si el inicio no es anterior al fin.
    """
    if inicio >= fin:
        raise AjustesError(
            f"La hora de fin {etiqueta} debe ser posterior a la de inicio.",
            campo=campo_fin,
        )


# Única fuente de verdad: clave -> (valor por defecto, validador)
AJUSTES = {
    "items_por_pagina": (25, _validar_items),
    "sitio_en_mantenimiento": (False, _validar_mantenimiento),
    "mensaje_mantenimiento": (
        "El sitio se encuentra en mantenimiento. Intente nuevamente más tarde.",
        _validar_mensaje,
    ),
    "horario_desayuno_inicio": (
        time(7, 0),
        partial(
            _validar_horario,
            campo="horario_desayuno_inicio",
            etiqueta="El inicio del desayuno",
        ),
    ),
    "horario_desayuno_fin": (
        time(10, 0),
        partial(
            _validar_horario,
            campo="horario_desayuno_fin",
            etiqueta="El fin del desayuno",
        ),
    ),
    "horario_almuerzo_inicio": (
        time(12, 0),
        partial(
            _validar_horario,
            campo="horario_almuerzo_inicio",
            etiqueta="El inicio del almuerzo",
        ),
    ),
    "horario_almuerzo_fin": (
        time(15, 0),
        partial(
            _validar_horario,
            campo="horario_almuerzo_fin",
            etiqueta="El fin del almuerzo",
        ),
    ),
    "horario_merienda_inicio": (
        time(15, 0),
        partial(
            _validar_horario,
            campo="horario_merienda_inicio",
            etiqueta="El inicio de la merienda",
        ),
    ),
    "horario_merienda_fin": (
        time(18, 0),
        partial(
            _validar_horario,
            campo="horario_merienda_fin",
            etiqueta="El fin de la merienda",
        ),
    ),
    "horario_cena_inicio": (
        time(19, 0),
        partial(
            _validar_horario,
            campo="horario_cena_inicio",
            etiqueta="El inicio de la cena",
        ),
    ),
    "horario_cena_fin": (
        time(22, 0),
        partial(
            _validar_horario,
            campo="horario_cena_fin",
            etiqueta="El fin de la cena",
        ),
    ),
    "horario_corte": (
        time(18, 0),
        partial(
            _validar_horario,
            campo="horario_corte",
            etiqueta="El horario de corte",
        ),
    ),
}
DEFAULTS = {clave: default for clave, (default, _) in AJUSTES.items()}


def obtener_ajustes():
    """Devuelve la fila única de configuración o informa que falta el seed.

    Returns:
        La instancia única de ``Configuration``.

    Raises:
        AjustesError: Si la configuración todavía no fue inicializada.
    """
    config = Configuration.obtener()
    if config is None:
        raise AjustesError(
            "La configuración no está inicializada. Ejecutar el seed."
        )
    return config


def actualizar_ajustes(
    actor,
    *,
    items_por_pagina,
    sitio_en_mantenimiento,
    mensaje_mantenimiento,
    horario_desayuno_inicio,
    horario_desayuno_fin,
    horario_almuerzo_inicio,
    horario_almuerzo_fin,
    horario_merienda_inicio,
    horario_merienda_fin,
    horario_cena_inicio,
    horario_cena_fin,
    horario_corte,
    **cambios_adicionales,
):
    """Valida y guarda todos los parámetros generales en una transacción.

    Valida los valores completos antes de mutar la configuración. Solo se
    permite la escritura a actores con el permiso ``configuracion_update``.

    Args:
        actor: Usuario que solicita la modificación.
        items_por_pagina: Cantidad de filas por página.
        sitio_en_mantenimiento: Indicador de mantenimiento.
        mensaje_mantenimiento: Texto mostrado durante el mantenimiento.
        horario_desayuno_inicio: Inicio del desayuno.
        horario_desayuno_fin: Fin del desayuno.
        horario_almuerzo_inicio: Inicio del almuerzo.
        horario_almuerzo_fin: Fin del almuerzo.
        horario_merienda_inicio: Inicio de la merienda.
        horario_merienda_fin: Fin de la merienda.
        horario_cena_inicio: Inicio de la cena.
        horario_cena_fin: Fin de la cena.
        horario_corte: Hora límite del día anterior a la fecha del pedido.
        **cambios_adicionales: Claves no reconocidas para detectar errores de llamada.

    Returns:
        La configuración actualizada.

    Raises:
        AjustesPermisoError: Si el actor no tiene permiso de actualización.
        AjustesError: Si algún valor horario o general es inválido.
    """
    if actor is None or not actor.has_permission(PERMISO_ACTUALIZAR):
        raise AjustesPermisoError(
            "No tiene permiso para modificar los ajustes.")

    cambios = {
        "items_por_pagina": items_por_pagina,
        "sitio_en_mantenimiento": sitio_en_mantenimiento,
        "mensaje_mantenimiento": mensaje_mantenimiento,
        "horario_desayuno_inicio": horario_desayuno_inicio,
        "horario_desayuno_fin": horario_desayuno_fin,
        "horario_almuerzo_inicio": horario_almuerzo_inicio,
        "horario_almuerzo_fin": horario_almuerzo_fin,
        "horario_merienda_inicio": horario_merienda_inicio,
        "horario_merienda_fin": horario_merienda_fin,
        "horario_cena_inicio": horario_cena_inicio,
        "horario_cena_fin": horario_cena_fin,
        "horario_corte": horario_corte,
        **cambios_adicionales,
    }
    desconocidas = set(cambios) - set(AJUSTES)
    if desconocidas:
        raise AjustesError(
            f"Ajustes desconocidos: {', '.join(sorted(desconocidas))}.")

    # Se valida todo antes de tocar la base: o se aplica todo o nada.
    validados = {c: AJUSTES[c][1](v) for c, v in cambios.items()}
    etiquetas = {
        "desayuno": "del desayuno",
        "almuerzo": "del almuerzo",
        "merienda": "de la merienda",
        "cena": "de la cena",
    }
    for comida, etiqueta in etiquetas.items():
        _validar_intervalo(
            validados[f"horario_{comida}_inicio"],
            validados[f"horario_{comida}_fin"],
            campo_fin=f"horario_{comida}_fin",
            etiqueta=etiqueta,
        )

    config = obtener_ajustes()
    diffs = {}
    for clave, nuevo in validados.items():
        anterior = getattr(config, clave)
        if anterior != nuevo:
            anterior_auditoria = (
                anterior.isoformat(timespec="minutes")
                if isinstance(anterior, time)
                else anterior
            )
            nuevo_auditoria = (
                nuevo.isoformat(timespec="minutes")
                if isinstance(nuevo, time)
                else nuevo
            )
            diffs[clave] = {
                "anterior": anterior_auditoria,
                "nuevo": nuevo_auditoria,
            }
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
