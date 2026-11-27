import { downloadMilestoneFile } from "../services/api"
import { useState } from 'react'
import { Button } from './ui/button'
import { useModal } from '../hooks/useModal'
import { validWorkLink } from '../utils/workSubmission'

export default function SubmissionDetails({ milestone }) {
  const [downloading, setDownloading] = useState(null)
  const showModal = useModal()
  const submission = milestone.submission
  if (!submission) return milestone.status === 'submitted' ? <p className="w-full text-xs text-[var(--muted-foreground)]">No deliverables attached to this earlier submission.</p> : null
  const download = async file => {
    if (downloading) return
    setDownloading(file.id)
    try {
      const url = URL.createObjectURL(await downloadMilestoneFile(milestone.id, file.id))
      const link = document.createElement('a'); link.href = url; link.download = file.name; document.body.appendChild(link); link.click(); link.remove()
      setTimeout(() => URL.revokeObjectURL(url), 1000)
    } catch (error) { await showModal(error.message, { title: 'Download failed' }) }
    finally { setDownloading(null) }
  }
  return <section aria-label={`Submitted work for ${milestone.title}`} className="w-full basis-full space-y-3 border-t border-[var(--border)] pt-4 mt-2">
    <h4 className="text-sm font-bold">Submitted work</h4>
    {submission.submittedAt && <p className="text-xs text-[var(--muted-foreground)]">Submitted {new Date(submission.submittedAt).toLocaleString()}</p>}
    {submission.notes && <p className="whitespace-pre-wrap break-words text-sm">{submission.notes}</p>}
    {submission.links?.filter(validWorkLink).map((link, index) => <a key={index} href={link} target="_blank" rel="noopener noreferrer" className="block break-all text-sm text-[var(--primary)] underline">{link}</a>)}
    {submission.files?.map(file => <div className="flex items-center justify-between gap-3 text-sm" key={file.id}><span className="min-w-0 break-all">{file.name} ({(file.size / 1024).toFixed(1)} KB)</span><Button type="button" variant="outline" size="sm" disabled={Boolean(downloading)} onClick={() => download(file)}>{downloading === file.id ? 'Downloading...' : 'Download'}</Button></div>)}
  </section>
}
