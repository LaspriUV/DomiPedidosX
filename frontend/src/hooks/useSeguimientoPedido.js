import { useEffect, useState } from 'react'
import { api, apiResponse } from '../api.js'
import { readSnapshots, validSnapshot } from '../utils/seguimiento.js'

const wait = (ms, signal) => new Promise(resolve => {
  const finish = () => { clearTimeout(timer); signal.removeEventListener('abort', finish); resolve() }
  const timer = setTimeout(finish, ms)
  signal.addEventListener('abort', finish, { once: true })
  if (signal.aborted) finish()
})

export default function useSeguimientoPedido(orderId) {
  const [state, setState] = useState({ snapshot: null, status: 'connecting', error: '', receivedAt: 0 })
  const [attempt, setAttempt] = useState(0)
  useEffect(() => {
    if (!orderId) return
    const controller = new AbortController()
    const signal = controller.signal
    let failures = 0, ended = false
    const apply = data => {
      if (signal.aborted) return
      if (!validSnapshot(data, orderId)) throw new Error('No se pudo interpretar el seguimiento del pedido.')
      ended = data.finalizado
      setState({ snapshot: data, receivedAt: performance.now(), status: ended ? 'ended' : failures >= 2 ? 'polling' : 'live', error: '' })
    }
    const reconnect = () => setAttempt(n => n + 1)
    const offline = () => {
      setState(s => ({ ...s, status: 'offline' }))
      controller.abort()
    }
    async function run() {
      setState(s => ({ ...s, snapshot: String(s.snapshot?.pedido.id_pedido) === String(orderId) ? s.snapshot : null, status: 'connecting', error: '' }))
      if (navigator.onLine === false) { offline(); return }
      while (!signal.aborted && !ended) {
        const request = new AbortController()
        const abort = () => request.abort()
        signal.addEventListener('abort', abort, { once: true })
        let timeout = setTimeout(abort, 12000)
        try {
          apply(await api(`/orders/${orderId}/tracking/`, { signal: request.signal }))
          if (ended || signal.aborted) break
          if (failures < 2) {
            const response = await apiResponse(`/orders/${orderId}/tracking/events/`, { signal: request.signal, headers: { Accept: 'text/event-stream' } })
            await readSnapshots(response, data => {
              clearTimeout(timeout)
              timeout = setTimeout(abort, 12000)
              apply(data)
              failures = 0
            })
          }
        } catch (error) {
          if (signal.aborted) break
          if ([401, 403, 404].includes(error.status)) {
            setState({ snapshot: null, status: 'denied', error: error.message, receivedAt: 0 })
            break
          }
          failures += 1
          setState(s => ({ ...s, status: navigator.onLine === false ? 'offline' : 'retrying', error: error.message }))
        } finally {
          clearTimeout(timeout)
          request.abort()
          signal.removeEventListener('abort', abort)
        }
        if (!ended) await wait(failures >= 2 ? 5000 : failures ? 2000 : 100, signal)
      }
    }
    window.addEventListener('offline', offline)
    window.addEventListener('online', reconnect)
    window.addEventListener('focus', reconnect)
    run()
    return () => {
      controller.abort()
      window.removeEventListener('offline', offline)
      window.removeEventListener('online', reconnect)
      window.removeEventListener('focus', reconnect)
    }
  }, [orderId, attempt])
  return { ...state, refresh: () => setAttempt(n => n + 1) }
}
