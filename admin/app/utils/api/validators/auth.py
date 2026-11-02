"""Validación del lado del servidor para los endpoints de la API."""

EMAIL_MAX = 120
PASSWORD_MAX = 128
ID_TOKEN_MAX = 4096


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


def validar_login_google(cuerpo):
    """Valida el body del login con Google de la API.

    Solo controla la presencia y el tamaño del ID token; su firma y
    sus claims se verifican en el service de Google.

    Args:
        cuerpo: JSON recibido (``None`` si el body no es JSON válido).

    Returns:
        Tupla ``(datos, errores)``: ``datos`` trae el ``id_token`` sin
        espacios alrededor y ``errores`` un dict por campo (vacío si es válido).
    """
    if not isinstance(cuerpo, dict):
        return {}, {"cuerpo": "El cuerpo debe ser un objeto JSON."}
    id_token = cuerpo.get("id_token")
    if not isinstance(id_token, str) or not id_token.strip():
        return {}, {"id_token": "El ID token de Google es obligatorio."}
    id_token = id_token.strip()
    if len(id_token) > ID_TOKEN_MAX:
        return {}, {"id_token": "El ID token de Google es demasiado largo."}
    return {"id_token": id_token}, {}
