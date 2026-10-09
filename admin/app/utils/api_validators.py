"""Validación del lado del servidor para los endpoints de la API."""

EMAIL_MAX = 120
PASSWORD_MAX = 128


def _tiene_controles(valor):
    """Indica si el texto contiene caracteres de control."""
    return any(ord(caracter) < 32 or ord(caracter) == 127 for caracter in valor)


def validar_login(cuerpo):
    """Valida el body del login de la API.

    Devuelve siempre una tupla ``(datos, errores)``: ``datos`` trae el
    email normalizado y la contraseña, y ``errores`` un dict por campo
    (vacío si todo está bien). El formato del email no se valida.
    """
    if not isinstance(cuerpo, dict):
        return {}, {"cuerpo": "El cuerpo debe ser un objeto JSON."}
    errores = {}
    email = cuerpo.get("email")
    if not isinstance(email, str):
        errores["email"] = "El email es obligatorio."
        email = ""
    else:
        email = email.strip().lower()
        if not email:
            errores["email"] = "El email es obligatorio."
        elif len(email) > EMAIL_MAX:
            errores["email"] = "El email no puede superar los 120 caracteres."
        elif _tiene_controles(email):
            errores["email"] = "El email contiene caracteres inválidos."
    password = cuerpo.get("password")
    if not isinstance(password, str) or not password:
        errores["password"] = "La contraseña es obligatoria."
        password = ""
    elif len(password) > PASSWORD_MAX:
        errores["password"] = "La contraseña no puede superar los 128 caracteres."
    return {"email": email, "password": password}, errores
