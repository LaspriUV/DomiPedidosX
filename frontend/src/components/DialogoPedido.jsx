import { useEffect, useRef } from 'react'

export default function DialogoPedido({ titleId, busy, onDismiss, children }) {
  const dialog = useRef(null)
  useEffect(() => {
    const element = dialog.current
    element.showModal()
    return () => element.close()
  }, [])

  return <dialog ref={dialog} className="confirmation-dialog pedido-dialog" aria-labelledby={titleId}
    onCancel={event => {
      event.preventDefault()
      if (!busy) onDismiss()
    }}>
    {children}
  </dialog>
}
