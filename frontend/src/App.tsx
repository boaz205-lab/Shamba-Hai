import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import "./App.css";

type BackendStatus = "checking" | "online" | "offline";
type Message = { role: "user" | "advisor"; text: string };

const NAV = [
  { label: "Home", href: "#home" },
  { label: "Weather", href: "#weather" },
  { label: "Advisor", href: "#advisor" },
];

// Sample data until backend/modules/weather exposes a real endpoint.
const FORECAST = [
  { day: "Wed", temp: 26, rain: 10 },
  { day: "Thu", temp: 24, rain: 60 },
  { day: "Fri", temp: 23, rain: 80 },
  { day: "Sat", temp: 25, rain: 30 },
  { day: "Sun", temp: 27, rain: 5 },
];

function App() {
  const [backend, setBackend] = useState<BackendStatus>("checking");
  const [messages, setMessages] = useState<Message[]>([
    { role: "advisor", text: "Hi! Ask me about your crops, planting dates or weather." },
  ]);
  const [draft, setDraft] = useState("");

  // /health is proxied to the FastAPI backend (see vite.config.ts).
  useEffect(() => {
    fetch("/health")
      .then((res) => setBackend(res.ok ? "online" : "offline"))
      .catch(() => setBackend("offline"));
  }, []);

  function send(e: FormEvent) {
    e.preventDefault();
    const text = draft.trim();
    if (!text) return;
    // TODO: POST to the LangGraph advisor endpoint once the backend has one.
    setMessages((m) => [
      ...m,
      { role: "user", text },
      { role: "advisor", text: "The advisor isn't connected to the backend yet." },
    ]);
    setDraft("");
  }

  return (
    <div className="shell">
      <aside className="sidebar">
        <p className="brand">Shamba Hai</p>
        <nav aria-label="Sidebar nav">
          <ul>
            {NAV.map((n) => (
              <li key={n.href}>
                <a href={n.href}>{n.label}</a>
              </li>
            ))}
          </ul>
        </nav>
      </aside>

      <main className="main">
        <header className="topbar" id="home">
          <h1>Farm dashboard</h1>
          <span className={`badge ${backend === "offline" ? "offline" : ""}`}>
            Backend: {backend}
          </span>
        </header>

        <section className="card" id="weather">
          <h2>5-day outlook</h2>
          <p className="hint">Sample data</p>
          <div className="forecast">
            {FORECAST.map((d) => (
              <div className="day" key={d.day}>
                {d.day}
                <strong>{d.temp}°C</strong>
                <span>{d.rain}% rain</span>
              </div>
            ))}
          </div>
        </section>

        <section className="card" id="advisor">
          <h2>Crop advisor</h2>
          <p className="hint">AI help for planting, pests and weather decisions</p>
          <div className="chat" aria-live="polite">
            {messages.map((m, i) => (
              <div key={i} className={`msg ${m.role}`}>
                {m.text}
              </div>
            ))}
          </div>
          <form className="composer" onSubmit={send}>
            <input
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              placeholder="e.g. When should I plant maize?"
              aria-label="Message the advisor"
            />
            <button type="submit">Send</button>
          </form>
        </section>

        <footer className="footer">&copy; 2026 Shamba Hai. All rights reserved.</footer>
      </main>
    </div>
  );
}

export default App;