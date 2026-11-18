import { getToken } from './tokenStorage'

/**
 * Cliente HTTP único del portal.
 * Lee la URL base desde VITE_API_BASE_URL y normaliza los errores de la API.
 */

const BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/+$/, '')
const TIMEOUT_MS = 15000

if (!BASE_URL) {
  throw new Error('Falta definir VITE_API_BASE_URL en portal/.env (ver .env.example).')
}

/** Error normalizado que lanza el cliente ante cualquier falla. */
export class ApiError extends Error {
  /**
   * @param {object} p
   * @param {number} p.status  Código HTTP (0 si fue error de red o timeout).
   * @param {string} p.tipo    validacion | no_autenticado | prohibido | no_encontrado
   *                           | conflicto | servidor | red | no_disponible | desconocido
   * @param {string} p.mensaje Mensaje legible para el usuario.
   * @param {string} [p.codigo]   Código de dominio devuelto por la API.
   * @param {*} [p.detalles]      Detalle (p. ej. campos inválidos en un 400).
   */
  constructor({ status, tipo, mensaje, codigo = null, detalles = null }) {
    super(mensaje)
    this.name = 'ApiError'
    this.status = status
    this.tipo = tipo
    this.codigo = codigo
    this.detalles = detalles
    this.reintentable = tipo === 'red' || tipo === 'servidor'
  }
}

const ERRORES = {
  400: ['validacion', 'Los datos enviados no son válidos.'],
  401: ['no_autenticado', 'Tu sesión expiró. Iniciá sesión nuevamente.'],
  403: ['prohibido', 'No tenés permiso para realizar esta operación.'],
  404: ['no_encontrado', 'El recurso no existe o fue eliminado.'],
  409: ['conflicto', 'La operación entra en conflicto con el estado actual.'],
  500: ['servidor', 'Ocurrió un error inesperado. Podés reintentar.'],
  503: ['no_disponible', 'El sistema se encuentra en mantenimiento.'],
}

const handlers = { onUnauthorized: null, onUnavailable: null }

/** Registra las acciones globales que se ejecutan ante respuestas 401 y 503.
 *
 * @param {{onUnauthorized?: (error: ApiError) => void, onUnavailable?: (error: ApiError) => void}} configuracion Manejadores globales de la API.
 */
export function setApiHandlers({ onUnauthorized, onUnavailable } = {}) {
  handlers.onUnauthorized = onUnauthorized ?? null
  handlers.onUnavailable = onUnavailable ?? null
}

/** Construye la URL completa y agrega los parámetros de consulta.
 *
 * @param {string} path Ruta relativa al prefijo base de la API.
 * @param {object} [params] Parámetros de consulta.
 * @returns {string} URL codificada para la solicitud.
 */
function construirUrl(path, params) {
  const url = `${BASE_URL}/${String(path).replace(/^\/+/, '')}`
  const qs = new URLSearchParams()
  Object.entries(params ?? {}).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') qs.append(k, v)
  })
  const query = qs.toString()
  return query ? `${url}?${query}` : url
}

/** Lee el cuerpo de una respuesta como JSON, si es posible.
 *
 * @param {Response} response Respuesta recibida del servidor.
 * @returns {Promise<*>} Cuerpo parseado o null si está vacío o no es JSON.
 */
async function leerJson(response) {
  const texto = await response.text()
  if (!texto) return null
  try {
    return JSON.parse(texto)
  } catch {
    return null
  }
}

/** Convierte una respuesta fallida al formato de error común del portal.
 *
 * @param {number} status Código HTTP de la respuesta.
 * @param {*} cuerpo Cuerpo de error devuelto por la API.
 * @returns {ApiError} Error normalizado para las vistas y servicios.
 */
function aApiError(status, cuerpo) {
  const [tipo, mensajeBase] =
    ERRORES[status] ?? (status >= 500 ? ERRORES[500] : ['desconocido', 'Error inesperado.'])
  const e = cuerpo?.error
  return new ApiError({
    status,
    tipo,
    mensaje: e?.mensaje || mensajeBase,
    codigo: e?.codigo ?? null,
    detalles: e?.detalles ?? null,
  })
}

/**
 * Ejecuta una solicitud contra la API y adjunta Bearer salvo que sea pública.
 *
 * @param {string} path Ruta relativa al prefijo base de la API.
 * @param {object} [opciones] Método, parámetros, cuerpo, encabezados y autenticación.
 * @returns {Promise<*>} Cuerpo JSON de la respuesta (null si no tiene).
 * @throws {ApiError}
 */
export async function request(
  path,
  { method = 'GET', params, body, headers = {}, auth = true, signal, responseType = 'json' } = {},
) {
  const finalHeaders = { Accept: 'application/json', ...headers }
  if (body !== undefined) finalHeaders['Content-Type'] = 'application/json'
  const token = auth ? getToken() : null
  if (token) finalHeaders.Authorization = `Bearer ${token}`

  const controller = new AbortController()
  const cancelarPorSenalExterna = () => controller.abort()
  if (signal?.aborted) {
    controller.abort()
  } else {
    signal?.addEventListener('abort', cancelarPorSenalExterna, { once: true })
  }
  const timer = setTimeout(() => controller.abort(), TIMEOUT_MS)

  let response
  try {
    response = await fetch(construirUrl(path, params), {
      method,
      headers: finalHeaders,
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal: controller.signal,
    })
  } catch (e) {
    if (signal?.aborted) throw e
    throw new ApiError({
      status: 0,
      tipo: 'red',
      mensaje:
        e.name === 'AbortError'
          ? 'El servidor tardó demasiado en responder.'
          : 'No se pudo conectar con el servidor.',
    })
  } finally {
    clearTimeout(timer)
    signal?.removeEventListener('abort', cancelarPorSenalExterna)
  }

  if (response.ok && responseType === 'blob') return response.blob()
  const data = await leerJson(response)
  if (response.ok) return data

  const error = aApiError(response.status, data)
  if (auth && error.status === 401) {
    void handlers.onUnauthorized?.(error)
  }
  if (error.status === 503) void handlers.onUnavailable?.(error)
  throw error
}

export const http = {
  get: (path, params, opts) => request(path, { ...opts, method: 'GET', params }),
  getBlob: (path, params, opts) => request(path, {
    ...opts,
    method: 'GET',
    params,
    responseType: 'blob',
    headers: { Accept: 'text/csv', ...opts?.headers },
  }),
  post: (path, body, opts) => request(path, { ...opts, method: 'POST', body }),
  put: (path, body, opts) => request(path, { ...opts, method: 'PUT', body }),
  delete: (path, opts) => request(path, { ...opts, method: 'DELETE' }),
}
