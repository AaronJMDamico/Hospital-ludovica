/**
 * Descarga un Blob generado por el navegador con un nombre de archivo indicado.
 *
 * @param {Blob} blob Contenido binario a descargar.
 * @param {string} nombreArchivo Nombre que tendrá el archivo descargado.
 * @returns {void}
 */
export function descargarBlob(blob, nombreArchivo) {
  const url = URL.createObjectURL(blob)
  const enlace = document.createElement('a')
  enlace.href = url
  enlace.download = nombreArchivo
  document.body.appendChild(enlace)
  enlace.click()
  enlace.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}
