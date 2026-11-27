import { useEffect, useState } from "react"
import { Link } from "react-router-dom"
import { adminApi } from "../../services/api"
import { Button } from "../../components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "../../components/ui/card"

export default function AdminDashboard() {
  const [analytics, setAnalytics] = useState(null)
  const [error, setError] = useState("")
  const load = () => {
    setError("")
    return adminApi.getAnalytics().then(setAnalytics).catch(err => setError(err.message))
  }
  useEffect(() => {
    let active = true
    adminApi.getAnalytics().then(data => { if (active) setAnalytics(data) }).catch(err => { if (active) setError(err.message) })
    return () => { active = false }
  }, [])
  const exportReport = () => {
    const blob = new Blob([JSON.stringify({generated_at: new Date().toISOString(), analytics}, null, 2)], {type: "application/json"})
    const url = URL.createObjectURL(blob)
    const link = document.createElement("a")
    link.href = url
    link.download = "skillsync-platform-report.json"
    link.click()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  }
  return <div className="space-y-8 animate-in">
    <div className="flex flex-wrap justify-between gap-4"><div><h1 className="text-3xl font-extrabold">System Control</h1><p>Platform analytics and administrative oversight.</p></div><Button variant="outline" disabled={!analytics || Boolean(error)} onClick={exportReport}>Export Report</Button></div>
    {error && <div role="alert">{error} <Button variant="outline" onClick={load}>Retry</Button></div>}
    {!analytics && !error && <p role="status">Loading analytics...</p>}
    {analytics && <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">{[["Total Users", analytics.total_users], ["Active Users", analytics.active_users], ["Total Projects", analytics.total_projects], ["Open Disputes", analytics.open_disputes]].map(([label, value]) => <Card key={label}><CardHeader><CardTitle>{label}</CardTitle></CardHeader><CardContent className="text-2xl font-bold">{value ?? 0}</CardContent></Card>)}</div>}
    <Card><CardHeader><CardTitle>Administration</CardTitle></CardHeader><CardContent className="flex flex-wrap gap-4">{[["Manage Users", "/admin/users"], ["Review Verifications", "/admin/verification"], ["Review Disputes", "/admin/disputes"], ["Platform Analytics", "/admin/analytics"]].map(([label, to]) => <Button asChild variant="outline" key={to}><Link to={to}>{label}</Link></Button>)}</CardContent></Card>
  </div>
}
