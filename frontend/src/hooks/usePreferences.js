import { useCallback, useSyncExternalStore } from "react"
import { defaults, normalizePreferences, preferenceKey, savePreferences } from "../utils/preferences"

function subscribe(callback) {
  window.addEventListener("storage", callback)
  window.addEventListener("preferences-changed", callback)
  return () => {
    window.removeEventListener("storage", callback)
    window.removeEventListener("preferences-changed", callback)
  }
}
export function usePreferences(userId) {
  const snapshot = useCallback(() => {
    try { return userId ? localStorage.getItem(preferenceKey(userId)) : null } catch { return null }
  }, [userId])
  const raw = useSyncExternalStore(subscribe, snapshot, () => null)
  let preferences = defaults
  try {
    const value = JSON.parse(raw)
    preferences = normalizePreferences(value)
  } catch { /* Invalid browser preferences use defaults. */ }
  const updatePreferences = next => {
    savePreferences(localStorage, userId, { ...preferences, ...next })
    window.dispatchEvent(new Event("preferences-changed"))
  }
  return { preferences, updatePreferences }
}
