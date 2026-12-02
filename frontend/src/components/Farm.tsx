import { useState } from 'react'
import type { ChangeEvent } from 'react'
import type { Farm as FarmData, Lang } from '../lib/types'
import { CROPS, STR } from '../lib/i18n'

interface Props {
  lang: Lang
  farm: FarmData
  setFarm: (f: FarmData) => void
  fillGps: () => Promise<boolean>
}

export default function Farm({ lang, farm, setFarm, fillGps }: Props) {
  const t = STR[lang].farm
  const [gpsFail, setGpsFail] = useState(false)
  const [busy, setBusy] = useState(false)

  const field = (key: keyof Omit<FarmData, 'crops'>) => ({
    value: farm[key],
    onChange: (e: ChangeEvent<HTMLInputElement>) => setFarm({ ...farm, [key]: e.target.value }),
  })

  const toggle = (crop: string) =>
    setFarm({
      ...farm,
      crops: farm.crops.includes(crop) ? farm.crops.filter((c) => c !== crop) : [...farm.crops, crop],
    })

  async function gps() {
    setBusy(true)
    setGpsFail(!(await fillGps()))
    setBusy(false)
  }

  return (
    <div className="stack">
      <div className="page-head">
        <h1>{t.title}</h1>
        <p className="muted">{t.sub}</p>
      </div>

      <section className="card form">
        <label>{t.name}<input type="text" autoComplete="name" {...field('name')} /></label>
        <label>{t.location}<input type="text" placeholder="Rongo" {...field('location')} /></label>
        <div className="grid two">
          <label>{t.lat}<input type="number" step="any" inputMode="decimal" placeholder="-0.7547" {...field('latitude')} /></label>
          <label>{t.lon}<input type="number" step="any" inputMode="decimal" placeholder="34.6030" {...field('longitude')} /></label>
        </div>
        <button className="btn ghost" onClick={gps} disabled={busy}>📡 {t.gps}</button>
        {gpsFail && <div className="note warn">{t.gpsFail}</div>}
        <label>{t.acreage}<input type="number" min="0" step="any" inputMode="decimal" {...field('acreage')} /></label>
      </section>

      <section className="card">
        <h2>{t.crops}</h2>
        <div className="chips">
          {CROPS.map((c) => (
            <button key={c} className={`chip${farm.crops.includes(c) ? ' on' : ''}`} onClick={() => toggle(c)}>
              {farm.crops.includes(c) ? '✓ ' : ''}{c}
            </button>
          ))}
        </div>
      </section>
      <p className="muted center">✓ {t.saved}</p>
    </div>
  )
}
