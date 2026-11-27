import { useCallback, useRef, useState } from "react"
import * as Dialog from "@radix-ui/react-dialog"
import { Button } from "./button"
import { ModalContext } from "./modal-context"

export function ModalProvider({ children }) {
  const [queue, setQueue] = useState([])
  const cancelRef = useRef(null)
  const current = queue[0]

  const showModal = useCallback((message, options = {}) => new Promise(resolve => {
    const returnFocus = document.activeElement
    setQueue(previous => [...previous, { message, ...options, resolve, returnFocus }])
  }), [])

  const close = (confirmed) => {
    current.resolve(confirmed)
    setQueue(previous => previous.slice(1))
  }

  return (
    <ModalContext.Provider value={showModal}>
      {children}
      <Dialog.Root open={Boolean(current)} onOpenChange={open => { if (!open && current) close(false) }}>
        {current && <Dialog.Portal>
          <Dialog.Overlay className="fixed inset-0 z-[100] bg-black/50 backdrop-blur-sm" />
          <Dialog.Content
            className="fixed left-1/2 top-1/2 z-[101] w-[calc(100%_-_2rem)] max-w-md -translate-x-1/2 -translate-y-1/2 rounded-2xl border border-[var(--border)] bg-[var(--card)] p-6 text-[var(--foreground)] shadow-xl focus:outline-none"
            onOpenAutoFocus={event => {
              if (current.confirm) { event.preventDefault(); cancelRef.current?.focus() }
            }}
            onCloseAutoFocus={event => {
              event.preventDefault()
              requestAnimationFrame(() => {
                if (current.returnFocus?.isConnected) current.returnFocus.focus()
              })
            }}
          >
            <Dialog.Title className="text-lg font-bold">{current.title || (current.confirm ? "Confirm action" : "Notification")}</Dialog.Title>
            <Dialog.Description className="mt-3 whitespace-pre-wrap break-words text-sm leading-6 text-[var(--muted-foreground)]">{current.message}</Dialog.Description>
            <div className="mt-6 flex justify-end gap-3">
              {current.confirm && <Button ref={cancelRef} type="button" variant="outline" onClick={() => close(false)}>Cancel</Button>}
              <Button type="button" variant={current.confirm ? "destructive" : "default"} onClick={() => close(true)}>{current.confirm ? "Confirm" : "OK"}</Button>
            </div>
          </Dialog.Content>
        </Dialog.Portal>}
      </Dialog.Root>
    </ModalContext.Provider>
  )
}
