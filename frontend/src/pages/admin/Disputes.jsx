import { useEffect, useState } from "react"
import * as Dialog from "@radix-ui/react-dialog"
import { adminApi } from "../../services/api"
import { useModal } from "../../hooks/useModal"
import { Button } from "../../components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "../../components/ui/card"

export default function AdminDisputes() {
  const [disputes, setDisputes] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState("")
  const [selected, setSelected] = useState(null)
  const [busy, setBusy] = useState(false)
  const showModal = useModal()
  const load = () => { setError(""); setLoading(true); return adminApi.getDisputes().then(res => setDisputes(res.disputes || [])).catch(err => setError(err.message)).finally(() => setLoading(false)) }
  useEffect(() => { load() }, [])
  const resolve = async (resolution_type) => {
    if (!await showModal(`Resolve this dispute with ${resolution_type}? This changes milestone funds.`, {confirm: true, title: "Resolve dispute"})) return
    setBusy(true)
    try { await adminApi.resolveDispute(selected.id, {resolution_type}); setSelected(null); await load() }
    catch (err) { await showModal(err.message, {title: "Resolution failed"}) }
    finally { setBusy(false) }
  }
  return <div className="space-y-8"><h1 className="text-3xl font-extrabold">Dispute Resolution</h1>
    {error && <div role="alert">{error} <Button onClick={load}>Retry</Button></div>}
    {loading ? <p role="status">Loading disputes...</p> : <Card><CardHeader><CardTitle>All Disputes</CardTitle></CardHeader><CardContent className="space-y-4">
      {!disputes.length && !error && <p>No disputes found.</p>}
      {disputes.map(dispute => <div key={dispute.id} className="flex justify-between gap-4 border-b border-[var(--border)] py-3"><div><p className="font-bold">{dispute.reason}</p><p className="text-sm">{dispute.status} | {new Date(dispute.created_at).toLocaleDateString()}</p></div><Button variant="outline" onClick={() => setSelected(dispute)}>Review</Button></div>)}
    </CardContent></Card>}
    <Dialog.Root open={Boolean(selected)} onOpenChange={open => {if (!open && !busy) setSelected(null)}}><Dialog.Portal><Dialog.Overlay className="fixed inset-0 bg-black/50 z-[60]"/><Dialog.Content className="fixed left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 w-[calc(100%_-_2rem)] max-w-xl max-h-[90vh] overflow-auto bg-[var(--card)] rounded-2xl p-6 z-[61] space-y-4">
      <Dialog.Title className="text-xl font-bold">Review dispute</Dialog.Title><Dialog.Description>{selected?.reason}</Dialog.Description>
      <p className="whitespace-pre-wrap">{selected?.description || "No description provided."}</p><dl className="text-sm break-all space-y-2">{[["Dispute", selected?.id], ["Milestone", selected?.milestone_id], ["Raised by", selected?.raised_by], ["Status", selected?.status], ["Resolution", selected?.resolution_type]].map(([label, value]) => <div key={label}><dt className="font-bold">{label}</dt><dd>{value || "Not available"}</dd></div>)}</dl>
      {selected?.status !== "resolved" && <div className="flex flex-wrap gap-2">{["refund", "release", "split"].map(type => <Button key={type} disabled={busy} onClick={() => resolve(type)}>{type === "refund" ? "Refund client" : type === "release" ? "Release to freelancer" : "Split 50/50"}</Button>)}</div>}
      <Dialog.Close asChild><Button variant="outline" disabled={busy}>Close</Button></Dialog.Close>
    </Dialog.Content></Dialog.Portal></Dialog.Root>
  </div>
}
