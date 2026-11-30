import { useEffect, useState } from 'react'
import { api } from '../api.js'

export default function useHorarioSede(sedeId) {
  const [horario, setHorario] = useState(null)
  const [horarioSedeId, setHorarioSedeId] = useState(null)
  const [error, setError] = useState('')
  const [cargando, setCargando] = useState(Boolean(sedeId))

  useEffect(() => {
    if (!sedeId) {
      setHorario(null)
      setError('')
      setCargando(false)
      return
    }

    let vigente = true
    const controller = new AbortController()

    async function cargar() {
      try {
        const data = await api(`/branches/${sedeId}/horario/`, {
          auth: false,
          signal: controller.signal,
        })
        if (
          typeof data?.esta_abierta !== 'boolean' ||
          !data.horario_atencion_apertura ||
          !data.horario_atencion_cierre
        ) {
          throw new Error('El servidor devolvió un horario de atención inválido.')
        }
        if (vigente) {
          setHorario(data)
          setHorarioSedeId(String(sedeId))
          setError('')
        }
      } catch (err) {
        if (vigente && err.name !== 'AbortError') {
          setHorario(null)
          setError(err.message)
        }
      } finally {
        if (vigente) setCargando(false)
      }
    }

    setHorario(null)
    setError('')
    setCargando(true)
    cargar()
    const interval = window.setInterval(cargar, 30000)
    return () => {
      vigente = false
      controller.abort()
      window.clearInterval(interval)
    }
  }, [sedeId])

  return {
    horario: horarioSedeId === String(sedeId) ? horario : null,
    error,
    cargando,
  }
}
