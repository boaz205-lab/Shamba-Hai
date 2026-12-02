import { useState } from 'react'
import type { Lang, View } from '../lib/types'
import { STR } from '../lib/i18n'
import { dayName, describe, irrigationAdvice } from '../lib/weather'
import type { WeatherState } from '../lib/weather'

interface Props {
  lang: Lang
  location: string
  weather: WeatherState
  hasCoords: boolean
  fillGps: () => Promise<boolean>
  go: (v: View) => void
}

export default function Weather({ lang, location, weather, hasCoords, fillGps, go }: Props) {
  const t = STR[lang].weather
  const [locating, setLocating] = useState(false)
  const [locError, setLocError] = useState(false)
  const w = weather.data

  async function locate() {
    setLocating(true)
    setLocError(!(await fillGps()))
    setLocating(false)
  }

  const now = w ? describe(w.current.weather_code, lang) : null

  return (
    <div className="stack">
      <div className="page-head">
        <h1>{t.title}</h1>
        {location && <span className="pill">📍 {location}</span>}
      </div>

      <div className="row">
        <button className="btn" onClick={locate} disabled={locating}>
          {locating ? t.locating : `📡 ${t.locate}`}
        </button>
        {hasCoords && <button className="btn ghost" onClick={weather.reload}>↻ {t.reload}</button>}
      </div>
      {locError && <div className="note warn">{t.locFail}</div>}

      {!hasCoords && !w && (
        <section className="card empty">
          <p>{t.noCoords}</p>
          <button className="btn" onClick={() => go('farm')}>{t.setup}</button>
        </section>
      )}

      {weather.status === 'loading' && !w && <p className="muted">{t.loading}</p>}
      {weather.status === 'error' && <div className="note warn">{w ? t.stale : t.failed}</div>}

      {w && now && (
        <>
          <section className="card now">
            <div className="now-row">
              <span className="big-icon">{now.icon}</span>
              <div>
                <div className="temp">{Math.round(w.current.temperature_2m)}°C</div>
                <div className="muted">{now.label}</div>
              </div>
            </div>
            <div className="stats">
              <div><small>{t.humidity}</small><strong>{w.current.relative_humidity_2m}%</strong></div>
              <div><small>{t.wind}</small><strong>{w.current.wind_speed_10m} km/h</strong></div>
              <div><small>{t.rain}</small><strong>{w.current.precipitation} mm</strong></div>
            </div>
          </section>

          <section className="card tipcard">
            <h2>💧 {t.hint}</h2>
            <p>{t.advice[irrigationAdvice(w)]}</p>
          </section>

          <section className="card">
            <h2>{t.week}</h2>
            <ul className="days">
              {w.daily.time.map((day, i) => {
                const rain = w.daily.precipitation_sum[i] ?? 0
                return (
                  <li key={day}>
                    <span className="d-name">{dayName(day, lang, i)}</span>
                    <span className="d-temp">
                      {Math.round(w.daily.temperature_2m_min[i])}° / <b>{Math.round(w.daily.temperature_2m_max[i])}°</b>
                    </span>
                    <span className="d-rain">
                      <span className="bar"><i style={{ width: `${Math.min(100, rain * 8)}%` }} /></span>
                      <em>{rain.toFixed(1)} mm</em>
                    </span>
                  </li>
                )
              })}
            </ul>
          </section>
        </>
      )}
    </div>
  )
}
