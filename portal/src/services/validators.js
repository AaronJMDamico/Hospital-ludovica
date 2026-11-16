/** Reglas de validación de entrada reutilizables en formularios del portal. */

/** Indica si un valor está presente después de quitar espacios. */
export function requerido(valor) {
  return String(valor ?? '').trim() ? '' : 'Este campo es obligatorio.'
}

/** Valida un DNI argentino con entre siete y ocho dígitos. */
export function validarDni(valor) {
  if (!String(valor ?? '').trim()) return ''
  return /^\d{7,8}$/.test(String(valor).trim()) ? '' : 'Ingresá un DNI de 7 u 8 dígitos.'
}

/** Valida una fecha real en formato dd/mm/aaaa. */
export function validarFecha(valor) {
  if (!String(valor ?? '').trim()) return ''
  const coincidencia = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec(String(valor).trim())
  if (!coincidencia) return 'Usá el formato dd/mm/aaaa.'
  const [, diaTexto, mesTexto, anioTexto] = coincidencia
  const dia = Number(diaTexto)
  const mes = Number(mesTexto)
  const anio = Number(anioTexto)
  const fecha = new Date(anio, mes - 1, dia)
  return fecha.getFullYear() === anio && fecha.getMonth() === mes - 1 && fecha.getDate() === dia
    ? ''
    : 'Ingresá una fecha válida.'
}

/** Valida el formato general de una dirección de correo electrónico. */
export function validarEmail(valor) {
  if (!String(valor ?? '').trim()) return ''
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(String(valor).trim())
    ? ''
    : 'Ingresá un correo electrónico válido.'
}

/** Comprueba que un número pertenezca al rango inclusivo indicado. */
export function validarRango(valor, minimo, maximo) {
  if (String(valor ?? '').trim() === '') return ''
  const numero = Number(valor)
  return Number.isFinite(numero) && numero >= minimo && numero <= maximo
    ? ''
    : `Ingresá un valor entre ${minimo} y ${maximo}.`
}

/** Crea una regla reutilizable para un rango numérico inclusivo. */
export function rango(minimo, maximo) {
  return (valor) => validarRango(valor, minimo, maximo)
}

/** Devuelve el primer mensaje de error producido por las reglas indicadas. */
export function validar(valor, reglas = []) {
  for (const regla of reglas) {
    const mensaje = regla(valor)
    if (mensaje) return mensaje
  }
  return ''
}
