export function horaEnFormato12(hora) {
  if (!hora) return ''
  const [horasTexto, minutosTexto] = hora.split(':')
  const horas = Number(horasTexto)
  const minutos = Number(minutosTexto)
  if (!Number.isInteger(horas) || !Number.isInteger(minutos)) return hora
  const hora12 = horas % 12 || 12
  return `${hora12}:${String(minutos).padStart(2, '0')} ${horas < 12 ? 'a. m.' : 'p. m.'}`
}

export function textoHorario(horario) {
  if (!horario) return ''
  return `${horaEnFormato12(horario.horario_atencion_apertura)}–${horaEnFormato12(horario.horario_atencion_cierre)}`
}
