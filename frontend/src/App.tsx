import { useCallback, useEffect, useRef, useState } from 'react'
import type { Backend, Farm as FarmData, Lang, Msg, QueuedQuestion, View } from './lib/types'
import { ask, getHealth, toMsg, uid } from './lib/api'
import { STR } from './lib/i18n'
import { useStored } from './lib/storage'
import { locate, useWeather } from './lib/weather'
import './App.css'
import Home from './components/Home'
import Advisor from './components/Advisor'
import Weather from './components/Weather'
import Farm from './components/Farm'

const DEFAULT_FARM: FarmData = {
  name: '',
  location: 'Rongo',
  latitude: '-0.7547',
  longitude: '34.6030',
  acreage: '',
  crops: ['Tomato'],
}

const VIEWS: View[] = ['home', 'advisor', 'weather', 'farm']
const ICONS: Record<View, string> = { home: '🏡', advisor: '💬', weather: '⛅', farm: '🌱' }

const fromHash = (): View => {
  const h = window.location.hash.slice(1) as View
  return VIEWS.includes(h) ? h : 'home'
}

function Logo() {
  return (
    <svg viewBox="0 0 64 64" width="34" height="34" aria-hidden="true">
      <rect width="64" height="64" rx="16" fill="#2f7d3b" />
      <path d="M32 52V30" stroke="#fff" strokeWidth="4" strokeLinecap="round" />
      <path d="M32 32C32 22 24 16 14 16c0 10 7 17 18 16z" fill="#fff" />
      <path d="M32 38c0-8 6-13 15-13 0 9-6 14-15 13z" fill="#c5e8cb" />
    </svg>
  )
}

export default function App() {
  const [view, setView] = useState<View>(fromHash)
  const [lang, setLang] = useStored<Lang>('shamba_hai_lang_v3', 'en')
  const [farm, setFarm] = useStored<FarmData>('shamba_hai_farm_v3', DEFAULT_FARM)
  const [queue, setQueue] = useStored<QueuedQuestion[]>('shamba_hai_queue_v3', [])
  const [backend, setBackend] = useState<Backend>('checking')
  const [messages, setMessages] = useState<Msg[]>(() => {
    try {
      return (JSON.parse(localStorage.getItem('shamba_hai_chat_v3') ?? '[]') as Msg[]).map((m) => ({
        ...m,
        imageUrl: undefined,
      }))
    } catch {
      return []
    }
  })
  const syncing = useRef(false)
  const weather = useWeather(farm.latitude, farm.longitude)
  const t = STR[lang]

  const go = useCallback((v: View) => {
    window.location.hash = v
    setView(v)
    window.scrollTo({ top: 0 })
  }, [])

  useEffect(() => {
    const onHash = () => setView(fromHash())
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [])

  useEffect(() => {
    try {
      localStorage.setItem('shamba_hai_chat_v3', JSON.stringify(messages.slice(-30).map((m) => ({ ...m, imageUrl: undefined }))))
    } catch {
      /* ignore quota errors */
    }
  }, [messages])

  useEffect(() => {
    document.documentElement.lang = lang
  }, [lang])

  // Backend health: on load, every 15s, and whenever the browser regains a connection.
  useEffect(() => {
    let active = true
    const check = async () => {
      const ok = await getHealth()
      if (active) setBackend(ok ? 'online' : 'offline')
    }
    void check()
    const timer = window.setInterval(check, 15000)
    window.addEventListener('online', check)
    return () => {
      active = false
      window.clearInterval(timer)
      window.removeEventListener('online', check)
    }
  }, [])

  // Replay questions asked while offline once the backend is reachable again.
  useEffect(() => {
    if (backend !== 'online' || queue.length === 0 || syncing.current) return
    syncing.current = true
    void (async () => {
      const sent: string[] = []
      for (const q of queue) {
        try {
          const r = await ask(q.question)
          setMessages((m) => [...m, toMsg(r)])
          sent.push(q.id)
        } catch {
          break
        }
      }
      if (sent.length) setQueue((cur) => cur.filter((q) => !sent.includes(q.id)))
      syncing.current = false
    })()
  }, [backend, queue, setQueue])

  const fillGps = useCallback(async () => {
    try {
      const p = await locate()
      setFarm((f) => ({ ...f, latitude: p.lat, longitude: p.lon }))
      return true
    } catch {
      return false
    }
  }, [setFarm])

  const hasCoords = Number.isFinite(parseFloat(farm.latitude)) && Number.isFinite(parseFloat(farm.longitude))

  return (
    <div className="app">
      <header className="top">
        <div className="brand">
          <Logo />
          <div>
            <b>Shamba Hai</b>
            <small>{t.tagline}</small>
          </div>
        </div>
        <nav className="tabs" aria-label="Main">
          {VIEWS.map((v) => (
            <button key={v} className={view === v ? 'active' : ''} onClick={() => go(v)}>
              {ICONS[v]} {t.nav[v]}
            </button>
          ))}
        </nav>
        <div className="tools">
          <span className={`status ${backend}`}><i />{t.status[backend]}</span>
          <button className="lang" onClick={() => setLang(lang === 'en' ? 'sw' : 'en')} aria-label="Language">
            {lang === 'en' ? 'SW' : 'EN'}
          </button>
        </div>
      </header>

      <main>
        {view === 'home' && (
          <Home lang={lang} farm={farm} weather={weather} backend={backend} queued={queue.length} go={go} />
        )}
        {view === 'advisor' && (
          <Advisor
            lang={lang}
            messages={messages}
            setMessages={setMessages}
            onBackend={setBackend}
            onQueue={(question) => setQueue((q) => [...q, { id: uid(), question }])}
          />
        )}
        {view === 'weather' && (
          <Weather lang={lang} location={farm.location} weather={weather} hasCoords={hasCoords} fillGps={fillGps} go={go} />
        )}
        {view === 'farm' && <Farm lang={lang} farm={farm} setFarm={setFarm} fillGps={fillGps} />}
      </main>

      <nav className="tabbar" aria-label="Main mobile">
        {VIEWS.map((v) => (
          <button key={v} className={view === v ? 'active' : ''} onClick={() => go(v)}>
            <span>{ICONS[v]}</span>
            {t.nav[v]}
          </button>
        ))}
      </nav>
    </div>
  )
}
