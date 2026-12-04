import { useEffect, useState } from 'react'
import { api } from '../api.js'

export default function useConsulta(url, interval = 0) {
  const [result, setResult] = useState({ url: null, data: null, error: '', loading: false })
  const [revision, setRevision] = useState(0)
  useEffect(() => {
    if (!url) return
    const controller = new AbortController()
    let running = false
    async function load() {
      if (running || controller.signal.aborted) return
      running = true
      setResult(s => ({ url, data: s.url === url ? s.data : null, error: '', loading: true }))
      try {
        const data = await api(url, { signal: controller.signal })
        if (data === null || data === undefined) throw new Error('El servidor no devolvió información válida.')
        if (!controller.signal.aborted) setResult({ url, data, error: '', loading: false })
      } catch (error) {
        if (!controller.signal.aborted) setResult({ url, data: null, error: error.message, loading: false })
      } finally { running = false }
    }
    load()
    const timer = interval ? setInterval(load, interval) : null
    if (interval) window.addEventListener('focus', load)
    return () => { controller.abort(); clearInterval(timer); window.removeEventListener('focus', load) }
  }, [url, interval, revision])
  return { ...(result.url === url ? result : { data: null, error: '', loading: !!url }), retry: () => setRevision(n => n + 1) }
}
