/** Comidas cuyos nombres coinciden con el catálogo y las respuestas de la API. */
export const COMIDAS_PEDIDO = Object.freeze([
  'Desayuno',
  'Almuerzo',
  'Merienda',
  'Cena',
])

/** Capitaliza visualmente el nombre de un tipo de menú sin alterar el dato original.
 *
 * @param {{nombre?: string}|string|null|undefined} menu Objeto de tipo de menú o su nombre.
 * @param {string} [valorVacio=''] Texto alternativo cuando no hay nombre.
 * @returns {string} Nombre del menú con la primera letra en mayúscula.
 */
export function nombreMenu(menu, valorVacio = '') {
  const texto = String(typeof menu === 'object' ? (menu?.nombre ?? '') : (menu ?? '')).trim()
  if (!texto) return valorVacio
  return texto.charAt(0).toLocaleUpperCase('es-AR') + texto.slice(1)
}
