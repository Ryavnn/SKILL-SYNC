import test from "node:test"
import assert from "node:assert/strict"
import { readPreferences, savePreferences, preferenceKey } from "./preferences.js"
const storage = () => { const values = new Map(); return { getItem: key => values.get(key) ?? null, setItem: (key, value) => values.set(key, value) } }
test("preferences persist and stay isolated per account", () => {
  const browser = storage()
  savePreferences(browser, "first", { unreadOnly: true, reduceMotion: true, theme: "light" })
  assert.deepEqual(readPreferences(browser, "first"), { unreadOnly: true, reduceMotion: true, theme: "light" })
  assert.deepEqual(readPreferences(browser, "second"), { unreadOnly: false, reduceMotion: false, theme: "light" })
})
test("invalid stored preferences fall back and signed-out writes fail", () => {
  const browser = storage()
  browser.setItem(preferenceKey("first"), "broken")
  assert.deepEqual(readPreferences(browser, "first"), { unreadOnly: false, reduceMotion: false, theme: "light" })
  assert.throws(() => savePreferences(browser, undefined, {}))
})

test("dark mode persists per account and invalid or absent themes default to light", () => {
  const browser = storage()
  savePreferences(browser, "first", { theme: "dark" })
  assert.equal(readPreferences(browser, "first").theme, "dark")
  assert.equal(readPreferences(browser, "second").theme, "light")
  browser.setItem(preferenceKey("second"), JSON.stringify({ theme: "system" }))
  assert.equal(readPreferences(browser, "second").theme, "light")
  browser.setItem(preferenceKey("second"), JSON.stringify({ unreadOnly: true }))
  assert.equal(readPreferences(browser, "second").theme, "light")
})
