export function notificarCambioInventario() {
  // Propagar a otras pestañas y al catálogo sin esperar al siguiente sondeo.
  try { localStorage.setItem('domi_menu_revision', String(Date.now())) } catch { /* almacenamiento bloqueado */ }
  window.dispatchEvent(new Event('domi:inventory-updated'))
  window.dispatchEvent(new Event('domi:menu-updated'))
}

export function fechaInventario(value) {
  if (!value) return 'Sin fecha registrada'
  return new Intl.DateTimeFormat('es-CO', { dateStyle: 'short', timeStyle: 'short', timeZone: 'America/Bogota' }).format(new Date(value))
}
