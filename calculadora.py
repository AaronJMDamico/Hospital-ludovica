from division import division
from multiplicar import multiplicar
from resta import restar
from suma import sumar
from validar_datos import *

print("Iniciando calculadora")
todo_validado = False
while not todo_validado:
    print("Por favor, ingrese la operación: ")
    print("~ Suma: +")
    print("~ Resta: -")
    print("~ Multiplicación: *")
    print("~ División: /")
    operador = input("Ingrese la operación: ")
    operando_1 = input("Ingrese el primer operando: ")
    operando_2 = input("Ingrese el segundo operando: ")

    todo_validado = True

    if operando_invalido(operando_1):
        print("El primer operando no es válido")
        todo_validado = False
    if operando_invalido(operando_2):
        print("El segundo operando no es válido")
        todo_validado = False
    if operador_invalido(operador):
        print("El operador no es válido")
        todo_validado = False

operando_1 = int(operando_1)
operando_2 = int(operando_2)

match operador:
    case "+":
        print(sumar(operando_1, operando_2))
    case "-":
        print(restar(operando_1, operando_2))
    case "*":
        print(multiplicar(operando_1, operando_2))
    case "/":
        res = division(operando_1, operando_2)
        if res is None:
            print("No se puede dividir por 0")
        else:
            print(f"{res:.2f}")
