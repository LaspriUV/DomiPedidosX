export function validSnapshot(data, orderId) {
  return data && String(data.pedido?.id_pedido) === String(orderId) && Array.isArray(data.etapas)
    && Array.isArray(data.pedido.detalles) && Number.isFinite(Date.parse(data.hora_servidor))
    && (data.eta === null || Number.isFinite(Date.parse(data.eta))) && typeof data.finalizado === 'boolean'
}

export function secondsLeft(snapshot, elapsedMs) {
  if (!snapshot?.eta || snapshot.finalizado) return null
  return Math.max(0, Math.ceil((Date.parse(snapshot.eta) - Date.parse(snapshot.hora_servidor) - elapsedMs) / 1000))
}

export async function readSnapshots(response, onSnapshot) {
  if (!response.headers.get('content-type')?.includes('text/event-stream') || !response.body?.getReader) {
    throw new Error('El canal de seguimiento no está disponible.')
  }
  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = '', frames = 0
  try {
    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true }).replace(/\r/g, '')
      if (buffer.length > 250000) throw new Error('Respuesta de seguimiento inválida.')
      let end
      while ((end = buffer.indexOf('\n\n')) >= 0) {
        const event = buffer.slice(0, end)
        buffer = buffer.slice(end + 2)
        const lines = event.split('\n')
        if (!lines.some(line => line === 'event: snapshot')) continue
        const data = lines.filter(line => line.startsWith('data:')).map(line => line.slice(5).trimStart()).join('\n')
        onSnapshot(JSON.parse(data))
        frames += 1
      }
    }
    if (!frames) throw new Error('No recibimos actualizaciones del pedido.')
  } finally {
    await reader.cancel().catch(() => {})
    reader.releaseLock()
  }
}
