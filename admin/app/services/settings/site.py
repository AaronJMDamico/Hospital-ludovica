"""Lectura de los parámetros generales del sistema."""
from app.database.models.configuration import Configuration
from app.services.settings.configuration import MAX_ITEMS_POR_PAGINA

DEFAULT_ITEMS_POR_PAGINA = 25
# El tope lo define el servicio de ajustes (valor de /configuracion/,
# validado entre 1 y MAX_ITEMS_POR_PAGINA): cada listado lo implementa a
# su manera pero todos respetan ese máximo.


def get_items_per_page():
    """Devuelve la cantidad de filas por página que deben usar los listados.

    Toma el valor de ``Configuration`` y lo acota entre 1 y el máximo de la
    consigna. Si el seed todavía no creó la fila, usa el valor por defecto.
    """
    config = Configuration.obtener()
    valor = config.items_por_pagina if config else DEFAULT_ITEMS_POR_PAGINA
    return max(1, min(valor, MAX_ITEMS_POR_PAGINA))
