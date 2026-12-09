import { useRef, useState } from 'react'
import { extractResumeFile } from '../../api/client'
import Field from '../ui/Field'
import { buttonGhost, buttonPrimary, buttonSecondary, inputClass } from '../ui/formStyles'

export interface ResumeFormState {
  name: string
  content: string
}

interface Props {
  title?: string
  value: ResumeFormState
  onChange: (value: ResumeFormState) => void
  onSave: () => void
  onCancel: () => void
  saving: boolean
  saveLabel: string
  canSave?: boolean
  namePlaceholder?: string
}

function uploadError(err: unknown): string {
  const detail = (err as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail
  return typeof detail === 'string' ? detail : 'Could not read that file.'
}

export default function ResumeForm({ title, value, onChange, onSave, onCancel, saving, saveLabel, canSave = true, namePlaceholder }: Props) {
  const fileRef = useRef<HTMLInputElement>(null)
  const [reading, setReading] = useState(false)
  const [fileError, setFileError] = useState<string | null>(null)

  async function onFile(file: File) {
    setReading(true)
    setFileError(null)
    try {
      const res = await extractResumeFile(file)
      const stem = file.name.replace(/\.[^.]+$/, '')
      onChange({ name: value.name || stem, content: res.data.text })
    } catch (err) {
      setFileError(uploadError(err))
    } finally {
      setReading(false)
      if (fileRef.current) fileRef.current.value = ''
    }
  }

  return (
    <div className="flex flex-col gap-4">
      {title && <h3 className="text-sm font-semibold text-fg">{title}</h3>}
      <Field label="Name">
        <input value={value.name} onChange={(e) => onChange({ ...value, name: e.target.value })} placeholder={namePlaceholder} className={inputClass} />
      </Field>
      <div className="flex flex-wrap items-center gap-3">
        <input
          ref={fileRef}
          type="file"
          accept=".pdf,.docx,.md,.markdown,.txt,application/pdf"
          className="sr-only"
          aria-label="Upload resume file"
          onChange={(e) => {
            const file = e.target.files?.[0]
            if (file) void onFile(file)
          }}
        />
        <button type="button" onClick={() => fileRef.current?.click()} disabled={reading} className={buttonSecondary}>
          {reading ? 'Reading file…' : 'Upload PDF, DOCX, or Markdown'}
        </button>
        <p className="text-sm text-muted">Or paste the text below. A master bank or a normal resume both work.</p>
      </div>
      {fileError && <p role="alert" className="text-sm text-brand-text">{fileError}</p>}
      <Field label="Content">
        <textarea value={value.content} onChange={(e) => onChange({ ...value, content: e.target.value })} rows={12} placeholder="Paste your resume text here…" className={`${inputClass} resize-y font-mono`} />
      </Field>
      <div className="flex items-center gap-3">
        <button type="button" onClick={onSave} disabled={saving || !canSave} className={buttonPrimary}>
          {saving ? 'Saving…' : saveLabel}
        </button>
        <button type="button" onClick={onCancel} className={buttonGhost}>Cancel</button>
      </div>
    </div>
  )
}
