/**
 * Utilidades de fechas del módulo de autorización.
 *
 * Las fechas viajan como 'AAAA-MM-DD' (formato de la API) y se operan como
 * objetos Date LOCALES armados con sus componentes. Nunca se usa
 * new Date('AAAA-MM-DD'): ese formato se interpreta como UTC y en Argentina
 * (UTC-3) mostraría el día anterior.
 */

export const NOMBRES_MES = [
  'Enero', 'Febrero', 'Marzo', 'Abril', 'Mayo', 'Junio',
  'Julio', 'Agosto', 'Septiembre', 'Octubre', 'Noviembre', 'Diciembre',
]

/** Date local -> 'AAAA-MM-DD'. */
export function aIso(fecha) {
  const mes = String(fecha.getMonth() + 1).padStart(2, '0')
  const dia = String(fecha.getDate()).padStart(2, '0')
  return `${fecha.getFullYear()}-${mes}-${dia}`
}

/** 'AAAA-MM-DD' -> Date local a medianoche. */
export function desdeIso(iso) {
  const [anio, mes, dia] = iso.split('-').map(Number)
  return new Date(anio, mes - 1, dia)
}

/** 'AAAA-MM-DD' -> 'dd/mm/aaaa' (formato exigido por la consigna). */
export function formatearFecha(iso) {
  const [anio, mes, dia] = iso.split('-')
  return `${dia}/${mes}/${anio}`
}

/** Suma (o resta, con negativos) días a una fecha ISO. */
export function sumarDias(iso, dias) {
  const fecha = desdeIso(iso)
  fecha.setDate(fecha.getDate() + dias)
  return aIso(fecha)
}

/** Lunes de la semana de la fecha (semana lunes-domingo, la habitual en Argentina). */
export function lunesDe(iso) {
  const fecha = desdeIso(iso)
  fecha.setDate(fecha.getDate() - ((fecha.getDay() + 6) % 7)) // getDay: 0 = domingo
  return aIso(fecha)
}

/** Domingo de la semana de la fecha. */
export function domingoDe(iso) {
  return sumarDias(lunesDe(iso), 6)
}

/**
 * Días que dibuja la grilla de un mes (mes: 1-12): completa las semanas
 * incluyendo los días de los meses vecinos, así el rango consultado coincide
 * con lo que se ve en pantalla.
 */
export function diasDeGrilla(anio, mes) {
  const primero = aIso(new Date(anio, mes - 1, 1))
  const ultimo = aIso(new Date(anio, mes, 0)) // día 0 del mes siguiente = último de este
  const dias = []
  // Comparar strings ISO es válido: el orden alfabético coincide con el cronológico.
  for (let dia = lunesDe(primero); dia <= domingoDe(ultimo); dia = sumarDias(dia, 1)) {
    dias.push(dia)
  }
  return dias
}
