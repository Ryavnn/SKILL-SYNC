import { useState } from "react"
import { Link } from "react-router-dom"
import { Bell, UserRound, SlidersHorizontal, Download, Trash2, Sun, Moon, ArrowUpRight } from "lucide-react"
import { useAuth } from "../hooks/useAuth"
import { useModal } from "../hooks/useModal"
import { usePreferences } from "../hooks/usePreferences"
import { notificationApi, clientApi, freelancerApi, adminApi } from "../services/api"
import { downloadCsv } from "./freelancer/report"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../components/ui/card"
import { Button } from "../components/ui/button"

export default function SettingsPage() {
  const { user } = useAuth()
  const { preferences, updatePreferences } = usePreferences(user?.id)
  const showModal = useModal()
  const [busy, setBusy] = useState("")
  if (!user) return null

  const run = async (name, action) => {
    if (busy) return
    setBusy(name)
    try { await action() } catch (error) { await showModal(error.message || "Could not complete this action. Please try again.", { title: "Settings" }) }
    finally { setBusy("") }
  }
  const togglePreference = async (key, enabled) => {
    try { updatePreferences({ [key]: enabled }) }
    catch { await showModal("Your browser could not save this preference. Allow local storage and try again.", { title: "Preference not saved" }) }
  }
  const exportData = () => run("export", async () => {
    const rows = [["Account overview"], ["Name", user.name], ["Email", user.email], ["Role", user.role], ["Exported at", new Date().toISOString()], []]
    if (user.role === "admin") {
      const data = await adminApi.getAnalytics()
      rows.push(["Platform metric", "Value"], ...Object.entries(data).filter(([, value]) => typeof value !== "object"))
    } else {
      const response = user.role === "client" ? await clientApi.getProjects() : await freelancerApi.getProjects()
      rows.push(["Project", "Status", "Budget minimum (KSh)", "Budget maximum (KSh)"], ...(response.data || []).map(project => [project.title, project.status, project.budgetMin, project.budgetMax]))
    }
    downloadCsv("skillsync-account-overview", rows)
  })

  return <div className="max-w-5xl space-y-8 animate-in pb-8">
    <div><p className="text-xs font-bold uppercase tracking-widest text-[var(--primary)]">Your workspace</p><h1 className="mt-2 text-3xl font-extrabold tracking-tight">Settings</h1><p className="mt-2 text-[var(--muted-foreground)]">Manage your account, notifications, and workspace preferences.</p></div>
    <div className="grid gap-6 lg:grid-cols-2">
      <Card className="border-none card-shadow"><CardHeader><CardTitle className="flex items-center gap-2"><UserRound className="w-5 h-5 text-[var(--primary)]" />Account</CardTitle><CardDescription>Your signed-in account information.</CardDescription></CardHeader><CardContent className="space-y-4">
        <dl className="space-y-4">{[["Full name", user.name], ["Email address", user.email], ["Account role", user.role]].map(([label, value]) => <div key={label}><dt className="text-xs font-bold text-[var(--muted-foreground)] uppercase tracking-wide">{label}</dt><dd className="mt-1 font-semibold break-words">{value || "Not provided"}</dd></div>)}</dl>
        {user.role === "freelancer" && <Button asChild variant="outline"><Link to="/freelancer/profile">Manage profile<ArrowUpRight className="w-4 h-4" /></Link></Button>}
      </CardContent></Card>
      <Card className="border-none card-shadow"><CardHeader><CardTitle className="flex items-center gap-2"><SlidersHorizontal className="w-5 h-5 text-[var(--primary)]" />Preferences</CardTitle><CardDescription>Saved for your account on this browser. These do not change email or phone notifications.</CardDescription></CardHeader><CardContent className="space-y-6">
        {[{key: "unreadOnly", label: "Show unread notifications only", help: "Hide read items in the notification menu."}, {key: "reduceMotion", label: "Reduce animations", help: "Limit movement and transitions throughout your workspace."}].map(item => <label key={item.key} className="flex items-start justify-between gap-4 cursor-pointer"><span><span className="block font-semibold">{item.label}</span><span className="block mt-1 text-sm text-[var(--muted-foreground)]">{item.help}</span></span><input type="checkbox" role="switch" checked={preferences[item.key]} onChange={event => togglePreference(item.key, event.target.checked)} className="mt-1 h-5 w-5 shrink-0 accent-indigo-600" /></label>)}
      </CardContent></Card>
      <Card className="border-none card-shadow"><CardHeader><CardTitle className="flex items-center gap-2"><Bell className="w-5 h-5 text-[var(--primary)]" />Notification tools</CardTitle><CardDescription>Keep your notification inbox up to date.</CardDescription></CardHeader><CardContent className="space-y-3"><Button disabled={Boolean(busy)} variant="outline" onClick={() => run("notifications", async () => { await notificationApi.markAllAsRead(); window.dispatchEvent(new Event("notifications-changed")); await showModal("All your notifications are marked as read.", { title: "Notifications updated" }) })}>{busy === "notifications" ? "Updating..." : "Mark all as read"}</Button><p className="text-xs text-[var(--muted-foreground)]">This also updates the unread indicator in the top bar.</p></CardContent></Card>
      <Card className="border-none card-shadow"><CardHeader><CardTitle className="flex items-center gap-2"><Download className="w-5 h-5 text-[var(--primary)]" />Workspace tools</CardTitle><CardDescription>Download your account overview and {user.role === "admin" ? "platform metrics" : "project information"}.</CardDescription></CardHeader><CardContent className="space-y-4">
        <Button variant="outline" disabled={Boolean(busy)} onClick={exportData}><Download className="w-4 h-4" />{busy === "export" ? "Preparing..." : "Export overview (CSV)"}</Button>
        {user.role === "client" && <div className="pt-4 border-t border-[var(--border)]"><p className="text-sm text-[var(--muted-foreground)] mb-3">Remove your saved project draft from this browser. Posted projects are unaffected.</p><Button variant="outline" disabled={Boolean(busy)} onClick={() => run("draft", async () => { if (!await showModal("Clear your saved project draft on this browser? Posted projects will remain.", { title: "Clear project draft", confirm: true })) return; localStorage.removeItem(`project-draft:${user.id}`); await showModal("Your local project draft has been cleared.", { title: "Draft cleared" }) })}><Trash2 className="w-4 h-4" />Clear local project draft</Button></div>}
      </CardContent></Card>
    </div>
    <Card className="border-none card-shadow"><CardHeader><CardTitle className="flex items-center gap-2"><Sun className="w-5 h-5 text-[var(--primary)]" />Appearance</CardTitle><CardDescription>Choose light or dark mode. Light is the default. Your choice is saved for your account on this browser.</CardDescription></CardHeader><CardContent><fieldset className="flex flex-wrap gap-3"><legend className="sr-only">Color theme</legend>{[{value: "light", label: "Light"}, {value: "dark", label: "Dark"}].map(({value, label}) => <label key={value} className="flex items-center gap-3 px-5 py-3 rounded-xl border border-[var(--border)] cursor-pointer has-checked:bg-[var(--secondary)] has-checked:border-[var(--primary)]"><input type="radio" name="theme" value={value} checked={preferences.theme === value} onChange={() => togglePreference("theme", value)} className="accent-indigo-600" />{value === "light" ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}<span className="font-semibold">{label}</span></label>)}</fieldset></CardContent></Card>
  </div>
}
