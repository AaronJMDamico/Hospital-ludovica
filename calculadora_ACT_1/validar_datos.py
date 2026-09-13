def operando_invalido(operando=str):
    return not operando.isnumeric()


def operador_invalido(operador=str):
    return (operador != "+" and operador != "-" and operador != "*" and operador != "/")
