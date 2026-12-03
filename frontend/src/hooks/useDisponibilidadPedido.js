import { useEffect, useRef, useState } from 'react'
import { api } from '../api.js'

export default function useDisponibilidadPedido(enabled, payload, validationError = '') {
  const key = JSON.stringify(payload)
  const [snapshot, setSnapshot] = useState(null)
  const [revision, setRevision] = useState(0)
  const request = useRef(null)
  useEffect(() => {
    if (!enabled || validationError) return
    let active = true
    let loading = false
    setSnapshot(previous => ({ key, data: previous?.key === key ? previous.data : null, error: '', loading: true }))
    async function check() {
      if (loading) return
      loading = true
      const controller = new AbortController()
      request.current = controller
      setSnapshot(previous => ({ key, data: previous?.key === key ? previous.data : null, error: '', loading: true }))
      try {
        const data = await api('/orders/availability/', { method: 'POST', body: key, signal: controller.signal })
        if (typeof data?.disponible !== 'boolean' || !Array.isArray(data.alternativas)) throw new Error('No se pudo verificar la disponibilidad de la sede. Intenta de nuevo.')
        if (active && !controller.signal.aborted) setSnapshot({ key, data, error: '', loading: false })
      } catch (err) {
        if (active && !controller.signal.aborted) setSnapshot({ key, data: null, error: err.message, loading: false })
      } finally {
        loading = false
      }
    }
    const debounce = window.setTimeout(check, 300)
    const interval = window.setInterval(check, 15000)
    window.addEventListener('focus', check)
    return () => {
      active = false
      request.current?.abort()
      window.clearTimeout(debounce)
      window.clearInterval(interval)
      window.removeEventListener('focus', check)
    }
  }, [enabled, key, validationError, revision])

  const current = snapshot?.key === key ? snapshot : null
  return {
    result: validationError ? null : current?.data,
    error: validationError || current?.error || '',
    checking: !validationError && (!current || current.loading),
    retry: () => setRevision(value => value + 1),
    reject: data => {
      request.current?.abort()
      setSnapshot({ key, data, error: '', loading: false })
    },
  }
}
