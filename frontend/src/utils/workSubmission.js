export const extensions = ['pdf', 'txt', 'md', 'csv', 'json', 'zip', 'doc', 'docx', 'xls', 'xlsx', 'ppt', 'pptx', 'png', 'jpg', 'jpeg', 'gif', 'webp', 'mp4']
export function validWorkLink(link) {
  try { const url = new URL(link); return ['http:', 'https:'].includes(url.protocol) && Boolean(url.hostname) && !url.username && !url.password } catch { return false }
}
export function validateWorkSubmission(notes, links, files) {
  const values = links.map(link => link.trim()).filter(Boolean)
  if (!notes.trim() && !values.length && !files.length) return 'Add notes, a link, or a file before submitting.'
  if (notes.length > 10000) return 'Notes must be 10,000 characters or fewer.'
  if (values.length > 10 || values.some(link => link.length > 2048 || !validWorkLink(link))) return 'Add up to 10 valid http or https links (2,048 characters each).'
  if (files.length > 5) return 'Attach up to 5 files.'
  if (files.some(file => file.size === 0 || file.size > 10 * 1024 * 1024)) return 'Each file must contain data and be 10 MB or smaller.'
  if (files.some(file => !extensions.includes(file.name.split('.').pop().toLowerCase()))) return 'Use documents, images, MP4, text, JSON, or ZIP files. Executables, HTML, and SVG are not accepted.'
  return ''
}
