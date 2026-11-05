import { reactive } from 'vue'
import { validar } from '@/services/validators'

/** Administra errores por campo para formularios del portal. */
export function useFormValidation(reglasPorCampo) {
  const errores = reactive({})
  const camposValidados = new Set()

  /** Valida un campo y conserva el resultado para su presentación. */
  function validarCampo(campo, valor) {
    camposValidados.add(campo)
    errores[campo] = validar(valor, reglasPorCampo[campo])
    return !errores[campo]
  }

  /** Valida todos los valores y devuelve si el formulario es válido. */
  function validarFormulario(valores) {
    let valido = true
    for (const [campo, reglas] of Object.entries(reglasPorCampo)) {
      camposValidados.add(campo)
      errores[campo] = validar(valores[campo], reglas)
      if (errores[campo]) valido = false
    }
    return valido
  }

  /** Copia errores por campo devueltos por el servidor. */
  function aplicarErroresServidor(detalles) {
    if (!detalles || typeof detalles !== 'object' || Array.isArray(detalles)) return false
    let aplicados = false
    for (const [campo, detalle] of Object.entries(detalles)) {
      if (!(campo in reglasPorCampo)) continue
      errores[campo] = Array.isArray(detalle) ? detalle.join(' ') : String(detalle)
      camposValidados.add(campo)
      aplicados = true
    }
    return aplicados
  }

  /** Limpia el error de un campo cuando el usuario lo modifica. */
  function limpiarError(campo) {
    if (camposValidados.has(campo)) errores[campo] = ''
  }

  /** Revalida en cada cambio solo los campos que ya se mostraron. */
  function validarCambio(campo, valor) {
    if (camposValidados.has(campo)) return validarCampo(campo, valor)
    return true
  }

  /** Borra todos los errores y reinicia el estado de validación. */
  function limpiarErrores() {
    for (const campo of Object.keys(errores)) delete errores[campo]
    camposValidados.clear()
  }

  return {
    errores,
    validarCampo,
    validarCambio,
    validarFormulario,
    aplicarErroresServidor,
    limpiarError,
    limpiarErrores,
  }
}
