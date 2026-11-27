export const preferenceKey = userId => `skillsync:preferences:${userId}`
export const defaults = { unreadOnly: false, reduceMotion: false, theme: "light" }
export function normalizePreferences(data) {
  return { unreadOnly: data?.unreadOnly === true, reduceMotion: data?.reduceMotion === true, theme: data?.theme === "dark" ? "dark" : "light" }
}
export function readPreferences(storage, userId) {
  try {
    const data = JSON.parse(storage.getItem(preferenceKey(userId)))
    return normalizePreferences(data)
  } catch { return { ...defaults } }
}
export function savePreferences(storage, userId, preferences) {
  if (!userId) throw new Error('Sign in to change preferences.')
  storage.setItem(preferenceKey(userId), JSON.stringify(normalizePreferences(preferences)))
}
