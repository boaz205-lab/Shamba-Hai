import { useEffect, useRef, useState } from 'react'
import type { ChangeEvent, Dispatch, FormEvent, SetStateAction } from 'react'
import type { Backend, Lang, Msg } from '../lib/types'
import { ask, toMsg, uid } from '../lib/api'
import { STR } from '../lib/i18n'

interface Props {
  lang: Lang
  messages: Msg[]
  setMessages: Dispatch<SetStateAction<Msg[]>>
  onBackend: (b: Backend) => void
  onQueue: (question: string) => void
}

function speak(text: string, lang: Lang) {
  if (!('speechSynthesis' in window)) return
  window.speechSynthesis.cancel()
  const u = new SpeechSynthesisUtterance(text)
  u.lang = lang === 'sw' ? 'sw-KE' : 'en-GB'
  window.speechSynthesis.speak(u)
}

export default function Advisor({ lang, messages, setMessages, onBackend, onQueue }: Props) {
  const t = STR[lang].advisor
  const [draft, setDraft] = useState('')
  const [photo, setPhoto] = useState<File | null>(null)
  const [preview, setPreview] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const fileRef = useRef<HTMLInputElement | null>(null)
  const endRef = useRef<HTMLDivElement | null>(null)

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [messages.length, busy])

  function pick(e: ChangeEvent<HTMLInputElement>) {
    const f = e.target.files?.[0]
    if (!f) return
    if (preview) URL.revokeObjectURL(preview)
    setPhoto(f)
    setPreview(URL.createObjectURL(f))
  }

  function dropPhoto() {
    setPhoto(null)
    setPreview(null)
    if (fileRef.current) fileRef.current.value = ''
  }

  const reply = (text: string, queued = false) =>
    setMessages((m) => [...m, { id: uid(), role: 'advisor', text, queued }])

  async function send(e?: FormEvent) {
    e?.preventDefault()
    const text = draft.trim()
    if ((!text && !photo) || busy) return
    const file = photo
    const question = text || t.photoDefault

    setMessages((m) => [...m, { id: uid(), role: 'user', text: text || t.photoSent, imageUrl: preview ?? undefined }])
    setDraft('')
    setPhoto(null)
    setPreview(null)
    if (fileRef.current) fileRef.current.value = ''
    setBusy(true)

    try {
      const r = await ask(question, file)
      onBackend('online')
      setMessages((m) => [...m, toMsg(r)])
    } catch (err) {
      if (err instanceof Error && err.message === 'http') {
        reply(t.failed)
      } else {
        onBackend('offline')
        if (file) {
          reply(t.photoOffline)
        } else {
          onQueue(question)
          reply(t.queued, true)
        }
      }
    } finally {
      setBusy(false)
    }
  }

  const shown: Msg[] = messages.length
    ? messages
    : [{ id: 'welcome', role: 'advisor', text: t.welcome }]

  return (
    <div className="chat">
      <div className="page-head">
        <h1>{t.title}</h1>
        <p className="muted">{t.sub}</p>
      </div>

      <div className="log" aria-live="polite">
        {shown.map((m) => (
          <div key={m.id} className={`msg ${m.role}`}>
            {m.imageUrl && <img className="msg-img" src={m.imageUrl} alt="" />}
            <p>{m.text}</p>
            {m.role === 'advisor' && (
              <div className="meta">
                {m.queued && <span className="chip warn">⏳</span>}
                {m.meta?.decision === 'needs_review' && <span className="chip warn">⚠ {t.review}</span>}
                {m.meta && <span className="chip">{Math.round(m.meta.confidence * 100)}% {t.confidence}</span>}
                {m.meta?.agents.map((a) => <span key={a} className="chip">{a}</span>)}
                {m.meta?.sources.map((s) => <span key={s} className="chip">{s}</span>)}
                {m.id !== 'welcome' && (
                  <button className="link" onClick={() => speak(m.text, lang)}>🔊 {t.listen}</button>
                )}
              </div>
            )}
          </div>
        ))}
        {busy && <div className="msg advisor typing"><p>{t.thinking}</p></div>}
        <div ref={endRef} />
      </div>

      {messages.length === 0 && (
        <div className="chips ideas">
          {t.ideas.map((i) => <button key={i} className="chip" onClick={() => setDraft(i)}>{i}</button>)}
        </div>
      )}

      {preview && (
        <div className="attached">
          <img src={preview} alt="" />
          <button className="link" onClick={dropPhoto}>✕ {t.remove}</button>
        </div>
      )}

      <form className="composer" onSubmit={send}>
        <input ref={fileRef} type="file" accept="image/*" capture="environment" hidden onChange={pick} />
        <button type="button" className="icon-btn" aria-label={t.attach} title={t.attach} onClick={() => fileRef.current?.click()}>📷</button>
        <input
          type="text"
          value={draft}
          placeholder={t.placeholder}
          onChange={(e) => setDraft(e.target.value)}
          enterKeyHint="send"
        />
        <button className="btn" type="submit" disabled={busy || (!draft.trim() && !photo)}>{t.send}</button>
      </form>
      {messages.length > 0 && (
        <button className="link center" onClick={() => setMessages([])}>{t.clear}</button>
      )}
    </div>
  )
}
