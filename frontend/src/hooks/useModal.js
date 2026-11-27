import { useContext } from "react"
import { ModalContext } from "../components/ui/modal-context"

export function useModal() {
  const showModal = useContext(ModalContext)
  if (!showModal) throw new Error("useModal must be used within ModalProvider")
  return showModal
}
