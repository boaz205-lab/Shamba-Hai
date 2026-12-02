import type { Backend, Farm, Lang, View } from '../lib/types'
import { STR } from '../lib/i18n'
import { describe, irrigationAdvice } from '../lib/weather'
import type { WeatherState } from '../lib/weather'

interface Props {
  lang: Lang
  farm: Farm
  weather: WeatherState
  backend: Backend
  queued: number
  go: (v: View) => void
}

export default function Home({ lang, farm, weather, backend, queued, go }: Props) {
  const t = STR[lang]
  const w = weather.data
  const now = w ? describe(w.current.weather_code, lang) : null

  return (
    <div className="stack">
      <section className="hero">
        <h1>{t.home.hello(farm.name)}</h1>
        <p>{t.home.sub}</p>
        {farm.location && <span className="pill">📍 {farm.location}</span>}
      </section>

      {backend === 'offline' && <div className="note warn">{t.home.offline}</div>}
      {queued > 0 && <div className="note">{t.home.queued(queued)}</div>}

      <div className="grid two">
        <button className="action" onClick={() => go('advisor')}>
          <span className="action-icon">💬</span>
          <strong>{t.home.ask}</strong>
          <small>{t.home.askSub}</small>
        </button>
        <button className="action" onClick={() => go('advisor')}>
          <span className="action-icon">🍃</span>
          <strong>{t.home.scan}</strong>
          <small>{t.home.scanSub}</small>
        </button>
      </div>

      <section className="card">
        <div className="card-head">
          <h2>{t.home.now}</h2>
          <button className="link" onClick={() => go('weather')}>{t.home.open} →</button>
        </div>
        {w && now ? (
          <>
            <div className="now-row">
              <span className="big-icon">{now.icon}</span>
              <div>
                <div className="temp">{Math.round(w.current.temperature_2m)}°C</div>
                <div className="muted">{now.label}</div>
              </div>
            </div>
            <p className="tip">💧 {t.weather.advice[irrigationAdvice(w)]}</p>
          </>
        ) : (
          <p className="muted">{t.home.setLoc}</p>
        )}
      </section>

      <section className="card">
        <h2>{t.home.crops}</h2>
        {farm.crops.length ? (
          <div className="chips">{farm.crops.map((c) => <span key={c} className="chip on">{c}</span>)}</div>
        ) : (
          <p className="muted">{t.home.noCrops}</p>
        )}
      </section>
    </div>
  )
}
