import { useRef, useState } from 'react'
import * as Dialog from '@radix-ui/react-dialog'
import { Button } from './ui/button'
import { Input } from './ui/input'
import { Textarea } from './ui/textarea'
import { extensions, validateWorkSubmission } from '../utils/workSubmission'

export default function WorkSubmissionDialog({ milestone, onClose, onSubmit }) {
  const [notes, setNotes] = useState('')
  const [links, setLinks] = useState([''])
  const [files, setFiles] = useState([])
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const locked = useRef(false)
  const submit = async event => {
    event.preventDefault()
    if (locked.current) return
    const problem = validateWorkSubmission(notes, links, files)
    setError(problem)
    if (problem) return
    locked.current = true; setBusy(true)
    const data = new FormData()
    data.append('notes', notes.trim())
    data.append('links', JSON.stringify(links.map(link => link.trim()).filter(Boolean)))
    files.forEach(file => data.append('files', file))
    try { await onSubmit(data); onClose() } catch (err) { setError(err.message || 'Could not submit work. Your inputs are kept; please try again.') }
    finally { locked.current = false; setBusy(false) }
  }
  return <Dialog.Root open onOpenChange={open => { if (!open && !locked.current) onClose() }}>
    <Dialog.Portal><Dialog.Overlay className="fixed inset-0 z-[80] bg-black/50" />
      <Dialog.Content onEscapeKeyDown={event => { if (busy) event.preventDefault() }} onPointerDownOutside={event => event.preventDefault()} className="fixed left-1/2 top-1/2 z-[81] w-[calc(100%_-_2rem)] max-w-xl max-h-[90vh] overflow-y-auto -translate-x-1/2 -translate-y-1/2 rounded-2xl bg-[var(--card)] text-[var(--foreground)] border border-[var(--border)] p-6 shadow-xl">
        <Dialog.Title className="text-xl font-bold">Submit work</Dialog.Title>
        <Dialog.Description className="mt-2 text-sm text-[var(--muted-foreground)]">{milestone.title}: add your deliverables for client review. Submitted work cannot be edited.</Dialog.Description>
        <form onSubmit={submit} className="mt-6 space-y-5">
          <fieldset disabled={busy} className="space-y-5">
            <label className="block text-sm font-semibold" htmlFor="work-notes">Notes<Textarea id="work-notes" value={notes} onChange={event => setNotes(event.target.value)} maxLength={10000} rows={4} placeholder="Describe what you completed and any instructions for review." className="mt-2" /></label>
            <div className="space-y-2"><p className="text-sm font-semibold">Links</p>{links.map((link, index) => <div className="flex gap-2" key={index}><Input aria-label={`Deliverable link ${index + 1}`} type="url" value={link} maxLength={2048} placeholder="https://..." onChange={event => setLinks(previous => previous.map((value, i) => i === index ? event.target.value : value))} /><Button type="button" variant="outline" aria-label={`Remove link ${index + 1}`} onClick={() => setLinks(previous => previous.filter((_, i) => i !== index))}>Remove</Button></div>)}<Button type="button" variant="outline" disabled={links.length >= 10} onClick={() => setLinks(previous => [...previous, ''])}>Add link</Button></div>
            <div className="space-y-2"><label className="block text-sm font-semibold" htmlFor="work-files">Files</label><Input id="work-files" type="file" multiple accept={extensions.map(value => '.' + value).join(',')} onChange={event => { setFiles(previous => [...previous, ...Array.from(event.target.files || [])]); event.target.value = '' }} /><p className="text-xs text-[var(--muted-foreground)]">Up to 5 files, 10 MB each. Documents, images, text, MP4, or ZIP.</p>{files.map((file, index) => <div className="flex justify-between gap-3 items-center text-sm" key={index}><span className="min-w-0 break-all">{file.name} ({(file.size / 1024).toFixed(1)} KB)</span><Button type="button" variant="ghost" onClick={() => setFiles(previous => previous.filter((_, i) => i !== index))} aria-label={`Remove ${file.name}`}>Remove</Button></div>)}</div>
          </fieldset>
          {error && <p role="alert" className="text-sm text-red-600">{error}</p>}
          <div className="flex justify-end gap-3"><Button type="button" variant="outline" disabled={busy} onClick={onClose}>Cancel</Button><Button type="submit" disabled={busy}>{busy ? 'Submitting...' : 'Submit for review'}</Button></div>
        </form>
      </Dialog.Content>
    </Dialog.Portal>
  </Dialog.Root>
}
