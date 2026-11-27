import { useEffect, useState } from "react"
import { adminApi } from "../../services/api"
import { Button } from "../../components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "../../components/ui/card"

export default function AdminAnalytics() {
  const [data, setData] = useState(null)
  const [error, setError] = useState("")
  const load = () => { setError(""); return adminApi.getAnalytics().then(setData).catch(err => setError(err.message)) }
  useEffect(() => {
    let active = true
    adminApi.getAnalytics().then(data => { if (active) setData(data) }).catch(err => { if (active) setError(err.message) })
    return () => { active = false }
  }, [])
  const metrics = [["Total Users", "total_users"], ["Active Users", "active_users"], ["Projects", "total_projects"], ["Contracts", "total_contracts"], ["Open Disputes", "open_disputes"], ["Dispute Rate (%)", "dispute_rate"], ["Total Volume (KSh)", "total_volume"], ["Total Payouts (KSh)", "total_payouts"], ["In Escrow (KSh)", "in_escrow"]]
  return <div className="space-y-8"><div className="flex justify-between gap-4"><h1 className="text-3xl font-extrabold">Platform Analytics</h1><Button variant="outline" onClick={load}>Refresh</Button></div>
    {error && <p role="alert">{error}</p>}
    {!data && !error && <p role="status">Loading analytics...</p>}
    {data && <p>Money mode: {data.payment_mode || "live"}. Paper balances are simulated, not cash.</p>}
    {data && <div className="grid grid-cols-1 md:grid-cols-3 gap-6">{metrics.map(([label, key]) => <Card key={key}><CardHeader><CardTitle>{label}</CardTitle></CardHeader><CardContent className="text-2xl font-bold">{Number(data[key] ?? 0).toLocaleString()}</CardContent></Card>)}</div>}
  </div>
}
