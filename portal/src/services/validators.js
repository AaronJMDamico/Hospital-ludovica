/** Reglas de validación de entrada reutilizables en formularios del portal. */

/** Normaliza espacios y puntos de un DNI antes de validarlo o buscarlo.
 *
 * @param {unknown} valor DNI o valor ingresado.
 * @returns {string} DNI normalizado.
 */
export function normalizarDni(valor) {
  return String(valor ?? '').trim().replace(/\s+/g, ' ').replaceAll('.', '')
}

/** Quita espacios laterales y colapsa espacios repetidos de un texto.
 *
 * @param {unknown} valor Texto ingresado.
 * @returns {string} Texto normalizado.
 */
export function normalizarTexto(valor) {
  return String(valor ?? '').trim().replace(/\s+/g, ' ')
}

/** Comprueba el formato común de un DNI argentino normalizado.
 *
 * @param {unknown} valor DNI normalizado.
 * @returns {boolean} True si contiene siete u ocho dígitos.
 */
export function esDniValido(valor) {
  return /^\d{7,8}$/.test(String(valor ?? '').trim())
}

/** Indica si un valor está presente después de quitar espacios. */
export function requerido(valor) {
  return String(valor ?? '').trim() ? '' : 'Este campo es obligatorio.'
}

/** Valida un DNI argentino con entre siete y ocho dígitos. */
export function validarDni(valor) {
  if (!String(valor ?? '').trim()) return ''
  return esDniValido(valor) ? '' : 'Ingresá un DNI de 7 u 8 dígitos.'
}

/** Valida el DNI obligatorio de una ficha de personal con su mensaje de formulario.
 *
 * @param {unknown} valor DNI ingresado.
 * @returns {string} Mensaje de error o cadena vacía si es válido.
 */
export function validarDniPersonal(valor) {
  const dni = normalizarDni(valor)
  if (!dni) return 'El DNI es obligatorio.'
  return esDniValido(dni)
    ? ''
    : 'El DNI debe contener solo números (7 u 8 dígitos).'
}

/** Valida nombre o apellido según las reglas compartidas del backend.
 *
 * @param {unknown} valor Nombre ingresado.
 * @param {string} campo Nombre visible del campo.
 * @returns {string} Mensaje de error o cadena vacía si es válido.
 */
export function validarNombre(valor, campo) {
  const nombre = normalizarTexto(valor)
  if (!nombre) return `El ${campo} es obligatorio.`
  const longitud = [...nombre].length
  if (longitud < 2 || longitud > 80) {
    return `El ${campo} debe tener entre 2 y 80 caracteres.`
  }
  return /^[\p{L}]+(?:[ '-][\p{L}]+)*$/u.test(nombre)
    ? ''
    : `El ${campo} solo puede contener letras, espacios, guiones y apóstrofes.`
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
