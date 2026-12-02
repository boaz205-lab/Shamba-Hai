import { useEffect, useState } from "react";

type Lang = "en" | "sw";

interface WeatherData {
  current?: {
    temperature_2m?: number;
    relative_humidity_2m?: number;
    precipitation?: number;
    wind_speed_10m?: number;
    weather_code?: number;
  };
  daily?: {
    time: string[];
    temperature_2m_max?: number[];
    temperature_2m_min?: number[];
    precipitation_sum?: number[];
  };
}

interface Props {
  lang: Lang;
  location: string;
  latitude: number | null;
  longitude: number | null;
}

// weather === null means the request failed; a missing or old key means still loading.
interface Result {
  key: string;
  weather: WeatherData | null;
}

const CACHE_PREFIX = "shamba_hai_weather_v1:";

// GET /api/weather/, falling back to the last saved forecast when offline.
async function loadWeather(lat: number, lon: number): Promise<WeatherData> {
  const cacheKey = `${CACHE_PREFIX}${lat},${lon}`;
  try {
    const res = await fetch(`/api/weather/?latitude=${lat}&longitude=${lon}`);
    if (!res.ok) throw new Error(String(res.status));
    const body = (await res.json()) as { data?: WeatherData };
    const data = body.data ?? {};
    try {
      localStorage.setItem(cacheKey, JSON.stringify(data));
    } catch {
      // ignore storage quota errors
    }
    return data;
  } catch (err) {
    try {
      const raw = localStorage.getItem(cacheKey);
      if (raw) return JSON.parse(raw) as WeatherData;
    } catch {
      // fall through to the original error
    }
    throw err;
  }
}

// WMO weather codes from Open-Meteo -> emoji.
function icon(code?: number): string {
  if (code === undefined) return "🌡️";
  if (code === 0) return "☀️";
  if (code <= 3) return "⛅";
  if (code <= 48) return "🌫️";
  if (code <= 67) return "🌧️";
  if (code <= 77) return "❄️";
  if (code <= 82) return "🌦️";
  return "⛈️";
}

const n = (v: number | undefined, digits = 0): string => (v === undefined ? "–" : v.toFixed(digits));

export default function WeatherPanel({ lang, location, latitude, longitude }: Props) {
  const sw = lang === "sw";
  const [result, setResult] = useState<Result | null>(null);
  const key = latitude !== null && longitude !== null ? `${latitude},${longitude}` : null;

  useEffect(() => {
    if (latitude === null || longitude === null) return;
    let active = true;
    const k = `${latitude},${longitude}`;
    loadWeather(latitude, longitude)
      .then((weather) => {
        if (active) setResult({ key: k, weather });
      })
      .catch(() => {
        if (active) setResult({ key: k, weather: null });
      });
    return () => {
      active = false;
    };
  }, [latitude, longitude]);

  const weather = result !== null && result.key === key ? result.weather : undefined;
  const loading = key !== null && weather === undefined;
  const failed = weather === null;
  const current = weather?.current;
  const daily = weather?.daily;

  const days = (daily?.time ?? []).map((date, i) => ({
    date,
    label:
      i === 0
        ? sw ? "Leo" : "Today"
        : new Date(`${date}T00:00:00`).toLocaleDateString(sw ? "sw-KE" : "en-KE", { weekday: "short" }),
    high: daily?.temperature_2m_max?.[i],
    low: daily?.temperature_2m_min?.[i],
    rain: daily?.precipitation_sum?.[i],
  }));

  return (
    <section className="card" id="weather">
      <div className="card-head">
        <div>
          <h2>{sw ? "Utabiri wa Siku 7" : "7-day outlook"}</h2>
          <p className="hint">{location || key || (sw ? "Eneo halijawekwa" : "No location set")}</p>
        </div>
      </div>

      {key === null && (
        <p className="hint" style={{ margin: 0 }}>
          {sw ? "Weka latitudo na longitudo ya shamba lako katika " : "Add your farm's latitude and longitude in "}
          <a href="#farm">{sw ? "Shamba Langu" : "My Farm"}</a>
          {sw ? " ili kupata utabiri." : " to load the forecast."}
        </p>
      )}
      {loading && <p className="hint" style={{ margin: 0 }}>{sw ? "Inapakia utabiri..." : "Loading forecast..."}</p>}
      {failed && (
        <p className="hint" style={{ margin: 0 }}>
          {sw ? "Imeshindwa kupakia utabiri. Angalia muunganisho wako." : "Couldn't load the forecast. Check your connection and the backend."}
        </p>
      )}

      {current && (
        <div className="wx-now">
          <span className="wx-temp">{icon(current.weather_code)} {n(current.temperature_2m)}°C</span>
          <span className="wx-stat">{sw ? "Unyevu" : "Humidity"} {n(current.relative_humidity_2m)}%</span>
          <span className="wx-stat">{sw ? "Upepo" : "Wind"} {n(current.wind_speed_10m)} km/h</span>
          <span className="wx-stat">{sw ? "Mvua" : "Rain now"} {n(current.precipitation, 1)} mm</span>
        </div>
      )}

      {days.length > 0 && (
        <div className="forecast">
          {days.map((d) => (
            <div className="day" key={d.date}>
              {d.label}
              <strong>{n(d.high)}°C</strong>
              <span>{sw ? "Chini" : "Low"} {n(d.low)}°C</span>
              <span>💧 {n(d.rain, 1)} mm</span>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}