// Un carrito contiene únicamente cantidades y preferencias. El precio y el nombre
// se leen del catálogo vigente de la sede al mostrarlo.
export function leerCarrito(clave) {
  if (!clave) return {}
  try {
    const guardado = JSON.parse(localStorage.getItem(clave))
    if (!guardado || typeof guardado !== 'object' || Array.isArray(guardado)) return {}
    return Object.fromEntries(Object.entries(guardado).filter(([id, linea]) =>
      /^\d+$/.test(id) && linea && Number.isInteger(linea.cantidad) &&
      linea.cantidad >= 1 && linea.cantidad <= 20 && typeof linea.nota === 'string'
    ))
  } catch {
    return {}
  }
}

export function guardarCarrito(clave, carrito) {
  if (!clave) return
  try {
    if (Object.keys(carrito).length) localStorage.setItem(clave, JSON.stringify(carrito))
    else localStorage.removeItem(clave)
  } catch {
    // La sesión sigue funcionando si el navegador deshabilita el almacenamiento.
  }
}

export function importeLinea(precio, cantidad) {
  return Math.round(Number(precio) * 100) * cantidad / 100
}
