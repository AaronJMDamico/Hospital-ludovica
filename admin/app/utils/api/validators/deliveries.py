"""Validadores de entrada para el módulo de entregas de la API."""
from datetime import datetime

PERSONAS_ENTREGA_MAX = 100


def _entero_positivo(valor):
    """Indica si ``valor`` es un entero positivo (los booleanos no cuentan)."""
    return isinstance(valor, int) and not isinstance(valor, bool) and valor > 0


def validar_entrega(cuerpo):
    """Valida el body de ``POST /api/deliveries``.

    Devuelve ``(datos, errores)``. Ignora cualquier fecha, hora o usuario
    que mande el cliente: esos datos los completa el servidor.
    """
    if not isinstance(cuerpo, dict):
        return {}, {"cuerpo": "El cuerpo debe ser un objeto JSON."}
    datos, errores = {}, {}

    ids = cuerpo.get("person_ids", cuerpo.get("persona_ids"))
    if not isinstance(ids, list) or not ids:
        errores["person_ids"] = "Debe ser una lista con al menos una persona."
    elif len(ids) > PERSONAS_ENTREGA_MAX:
        errores["person_ids"] = "No puede superar las 100 personas por entrega."
    elif not all(_entero_positivo(i) for i in ids):
        errores["person_ids"] = "Todos los ids deben ser enteros positivos."
    elif len(set(ids)) != len(ids):
        errores["person_ids"] = "No puede haber personas repetidas."
    else:
        datos["person_ids"] = ids

    tipo_comida = cuerpo.get("tipo_comida")
    if not isinstance(tipo_comida, str) or tipo_comida.strip().lower() not in {
        "desayuno", "almuerzo", "merienda", "cena"
    }:
        errores["tipo_comida"] = "Debe ser desayuno, almuerzo, merienda o cena."
    else:
        datos["tipo_comida"] = tipo_comida.strip().lower()

    responsable = cuerpo.get("responsable")
    if responsable is not None:
        if _entero_positivo(responsable):
            datos["responsable_id"] = responsable
        elif isinstance(responsable, dict):
            faltantes = [
                campo for campo in ("dni", "nombre", "apellido")
                if not isinstance(responsable.get(campo), str)
                or not responsable[campo].strip()
            ]
            if faltantes:
                errores["responsable"] = (
                    "Un responsable no registrado requiere dni, nombre y apellido."
                )
            elif (
                not responsable["dni"].strip().isdigit()
                or not 7 <= len(responsable["dni"].strip()) <= 10
                or len(responsable["nombre"].strip()) > 80
                or len(responsable["apellido"].strip()) > 80
            ):
                errores["responsable"] = (
                    "El DNI debe contener entre 7 y 10 dígitos y el nombre y "
                    "apellido no pueden superar los 80 caracteres."
                )
            else:
                datos["responsable_tercero"] = {
                    campo: responsable[campo].strip()
                    for campo in ("dni", "nombre", "apellido")
                }
        else:
            errores["responsable"] = (
                "Debe ser el id de una persona o los datos de un tercero."
            )
    elif isinstance(ids, list) and len(ids) > 1:
        errores["responsable"] = (
            "El responsable es obligatorio para retiros de varias personas."
        )
    return datos, errores


def validar_filtros_entregas(args):
    """Valida los filtros de ``GET /api/deliveries``.

    Devuelve ``(datos, errores)``. Todos los filtros son opcionales.
    """
    datos, errores = {}, {}

    fecha = (args.get("fecha") or "").strip()
    if fecha:
        try:
            datos["fecha"] = datetime.strptime(fecha, "%Y-%m-%d").date()
        except ValueError:
            errores["fecha"] = "Formato inválido, usar AAAA-MM-DD."

    for campo in ("sector_id", "tipo_comida_id"):
        valor = (args.get(campo) or "").strip()
        if valor:
            if not (valor.isascii() and valor.isdigit()):
                errores[campo] = "Debe ser un número entero."
            else:
                datos[campo] = int(valor)
    return datos, errores
