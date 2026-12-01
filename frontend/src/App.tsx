import { useEffect, useRef, useState } from "react";
import type { ChangeEvent, FormEvent } from "react";
import "./App.css";

type BackendStatus = "checking" | "online" | "offline";
type Lang = "en" | "sw";

type ForecastDay = {
  day: string;
  temp: number;
  rain: number;
};

type DiagnosisDetail = {
  crop: string;
  condition: string;
  confidence: number;
  escalateToExpert: boolean;
  escalationReason?: string;
  treatment: string;
  prevention: string;
  weatherTip: string;
  marketTip: string;
};

type Message = {
  id: string;
  role: "user" | "advisor";
  text: string;
  imageUrl?: string;
  diagnosis?: DiagnosisDetail;
  queuedOffline?: boolean;
};

type CalendarItem = {
  date: string;
  crop: string;
  task: string;
  notes: string;
  priority: "High" | "Medium" | "Low";
};

type FarmProfile = {
  farmerId: number | null;
  farmerName: string;
  location: string;
  acreage: string;
  crops: string[];
};

type QueuedQuery = {
  text: string;
  crop: string;
  lang: Lang;
};

const CROP_OPTIONS = ["Tomato", "Maize", "Potato", "Kale (Sukuma Wiki)", "Beans"];

const STORAGE_KEYS = {
  FARM: "shamba_hai_farm_v2",
  MESSAGES: "shamba_hai_messages_v2",
  QUEUE: "shamba_hai_offline_queue_v2",
};

const EMPTY_FARM: FarmProfile = {
  farmerId: null,
  farmerName: "",
  location: "",
  acreage: "",
  crops: [],
};

function readStorage<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(key);
    return raw ? (JSON.parse(raw) as T) : fallback;
  } catch {
    return fallback;
  }
}

function writeStorage<T>(key: string, value: T): void {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch {
    // Ignore storage quota errors
  }
}

function App() {
  const [lang, setLang] = useState<Lang>("en");
  const [backend, setBackend] = useState<BackendStatus>("checking");

  const [farm, setFarm] = useState<FarmProfile>(() =>
    readStorage<FarmProfile>(STORAGE_KEYS.FARM, EMPTY_FARM)
  );

  const [forecast, setForecast] = useState<ForecastDay[]>([]);
  const [calendar, setCalendar] = useState<CalendarItem[]>([]);

  const [messages, setMessages] = useState<Message[]>(() =>
    readStorage<Message[]>(STORAGE_KEYS.MESSAGES, [
      {
        id: "welcome",
        role: "advisor",
        text: "Ask a question about your crops, upload a leaf photo, or record a voice note.",
      },
    ])
  );

  const [draft, setDraft] = useState("");
  const [selectedCrop, setSelectedCrop] = useState<string>("");
  const [imageFile, setImageFile] = useState<File | null>(null);
  const [imagePreview, setImagePreview] = useState<string | null>(null);
  const [audioBlob, setAudioBlob] = useState<Blob | null>(null);
  const [isRecording, setIsRecording] = useState(false);
  const [isSending, setIsSending] = useState(false);
  const [queuedCount, setQueuedCount] = useState<number>(() =>
    readStorage<QueuedQuery[]>(STORAGE_KEYS.QUEUE, []).length
  );
  const [farmSavedBanner, setFarmSavedBanner] = useState(false);

  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);

  const NAV = [
    { label: lang === "sw" ? "Nyumbani" : "Home", href: "#home" },
    { label: lang === "sw" ? "Hali ya Hewa" : "Weather", href: "#weather" },
    { label: lang === "sw" ? "Mshauri wa AI" : "Advisor", href: "#advisor" },
    { label: lang === "sw" ? "Kalenda" : "Calendar", href: "#calendar" },
    { label: lang === "sw" ? "Shamba Langu" : "My Farm", href: "#farm" },
  ];

  useEffect(() => {
    writeStorage(STORAGE_KEYS.MESSAGES, messages.slice(-20));
  }, [messages]);

  useEffect(() => {
    writeStorage(STORAGE_KEYS.FARM, farm);
  }, [farm]);

  useEffect(() => {
    let active = true;

    async function checkBackendAndSync() {
      try {
        const res = await fetch("/health");
        if (!active) return;
        if (!res.ok) {
          setBackend("offline");
          return;
        }
        setBackend("online");

        const pending = readStorage<QueuedQuery[]>(STORAGE_KEYS.QUEUE, []);
        if (pending.length > 0 && farm.farmerId !== null) {
          const syncRes = await fetch("/api/v1/sync", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ farmer_id: farm.farmerId, items: pending }),
          }).catch(() => null);

          if (syncRes && syncRes.ok) {
            writeStorage(STORAGE_KEYS.QUEUE, []);
            setQueuedCount(0);
          }
        }

        if (farm.farmerId !== null) {
          const calRes = await fetch(`/api/v1/calendar/${farm.farmerId}`).catch(() => null);
          if (calRes && calRes.ok) {
            const data = await calRes.json();
            if (Array.isArray(data.schedule)) {
              setCalendar(data.schedule);
            }
            if (Array.isArray(data.forecast)) {
              setForecast(data.forecast);
            }
          }
        }
      } catch {
        if (active) setBackend("offline");
      }
    }

    checkBackendAndSync();
    const timer = window.setInterval(checkBackendAndSync, 20000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [farm.farmerId]);

  function speakText(text: string) {
    if (!("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = lang === "sw" ? "sw-KE" : "en-US";
    window.speechSynthesis.speak(utterance);
  }

  function handleImageSelect(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setImageFile(file);
    setImagePreview(URL.createObjectURL(file));
  }

  function clearAttachments() {
    setImageFile(null);
    setImagePreview(null);
    setAudioBlob(null);
    if (fileInputRef.current) fileInputRef.current.value = "";
  }

  async function toggleRecording() {
    if (isRecording && mediaRecorderRef.current) {
      mediaRecorderRef.current.stop();
      setIsRecording(false);
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream);
      audioChunksRef.current = [];
      recorder.ondataavailable = (ev) => {
        if (ev.data.size > 0) audioChunksRef.current.push(ev.data);
      };
      recorder.onstop = () => {
        const blob = new Blob(audioChunksRef.current, { type: "audio/webm" });
        setAudioBlob(blob);
        stream.getTracks().forEach((track) => track.stop());
      };
      recorder.start();
      mediaRecorderRef.current = recorder;
      setIsRecording(true);
    } catch {
      setIsRecording(false);
    }
  }

  async function send(e: FormEvent) {
    e.preventDefault();
    const text = draft.trim();
    if (!text && !imageFile && !audioBlob) return;

    const userText =
      text ||
      (imageFile
        ? lang === "sw"
          ? `[Picha imepakiwa${selectedCrop ? `: ${selectedCrop}` : ""}]`
          : `[Image uploaded${selectedCrop ? `: ${selectedCrop}` : ""}]`
        : lang === "sw"
        ? "[Ujumbe wa sauti umetumwa]"
        : "[Voice recording attached]");

    const userMsg: Message = {
      id: `u_${Date.now()}`,
      role: "user",
      text: userText,
      imageUrl: imagePreview || undefined,
    };

    setMessages((prev) => [...prev, userMsg]);
    setDraft("");
    setIsSending(true);

    try {
      const formData = new FormData();
      if (farm.farmerId !== null) {
        formData.append("farmer_id", String(farm.farmerId));
      }
      formData.append("language", lang);
      formData.append("text_query", text);
      formData.append("crop_hint", selectedCrop);
      if (imageFile) formData.append("image_file", imageFile);
      if (audioBlob) formData.append("audio_file", audioBlob, "voice.webm");

      const res = await fetch("/api/v1/consult", {
        method: "POST",
        body: formData,
      });

      if (!res.ok) throw new Error("Backend unavailable");
      const data = await res.json();
      setBackend("online");

      const diagnosis: DiagnosisDetail = {
        crop: data.detected_crop || selectedCrop || "Crop",
        condition: data.diagnosis?.condition || "",
        confidence: Number(data.diagnosis?.confidence ?? 0),
        escalateToExpert: Boolean(data.diagnosis?.escalate_to_expert),
        escalationReason: data.diagnosis?.escalation_reason,
        treatment: data.advisory?.treatment || "",
        prevention: data.advisory?.prevention || "",
        weatherTip: data.alerts?.weather || "",
        marketTip: data.alerts?.market_insight || "",
      };

      const summaryText = [diagnosis.condition, diagnosis.treatment]
        .filter(Boolean)
        .join(": ");

      setMessages((prev) => [
        ...prev,
        {
          id: `a_${Date.now()}`,
          role: "advisor",
          text: summaryText || (lang === "sw" ? "Jibu limepokelewa." : "Response received."),
          diagnosis,
        },
      ]);
    } catch {
      setBackend("offline");
      const queue = readStorage<QueuedQuery[]>(STORAGE_KEYS.QUEUE, []);
      queue.push({ text: userText, crop: selectedCrop, lang });
      writeStorage(STORAGE_KEYS.QUEUE, queue);
      setQueuedCount(queue.length);

      setMessages((prev) => [
        ...prev,
        {
          id: `a_${Date.now()}`,
          role: "advisor",
          text:
            lang === "sw"
              ? "Seva haipatikani kwa sasa. Swali lako limehifadhiwa na litatumwa kiotomatiki mtandao ukirudi."
              : "Backend is currently offline. Your query has been queued locally and will sync automatically once connected.",
          queuedOffline: true,
        },
      ]);
    } finally {
      clearAttachments();
      setIsSending(false);
    }
  }

  function toggleFarmCrop(crop: string) {
    setFarm((prev) => {
      const exists = prev.crops.includes(crop);
      const nextCrops = exists
        ? prev.crops.filter((c) => c !== crop)
        : [...prev.crops, crop];

      if (selectedCrop && !nextCrops.includes(selectedCrop)) {
        setSelectedCrop(nextCrops[0] || "");
      }
      return { ...prev, crops: nextCrops };
    });
  }

  async function handleSaveFarm(e: FormEvent) {
    e.preventDefault();
    setFarmSavedBanner(true);
    window.setTimeout(() => setFarmSavedBanner(false), 2500);

    try {
      const res = await fetch("/api/v1/farms", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          farmer_id: farm.farmerId,
          full_name: farm.farmerName,
          location_name: farm.location,
          acreage: parseFloat(farm.acreage) || 0,
          crops: farm.crops,
        }),
      });
      if (res.ok) {
        const data = await res.json();
        const savedId = data.farmer_id ?? data.id ?? farm.farmerId;
        if (savedId !== undefined && savedId !== null) {
          setFarm((prev) => ({ ...prev, farmerId: Number(savedId) }));
        }
      }
    } catch {
      // Saved locally in state/localStorage until backend is online
    }
  }

  function handleResetProfile() {
    setFarm(EMPTY_FARM);
    setSelectedCrop("");
    setForecast([]);
    setCalendar([]);
    localStorage.removeItem(STORAGE_KEYS.FARM);
  }

  const cropChoices = farm.crops.length > 0 ? farm.crops : CROP_OPTIONS;
  const profileSummary = [farm.farmerName, farm.location].filter(Boolean).join(" • ");

  return (
    <div className="shell">
      <aside className="sidebar">
        <p className="brand">Shamba Hai</p>
        {profileSummary && <p className="brand-sub">{profileSummary}</p>}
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
          <div>
            <h1>{lang === "sw" ? "Dashibodi ya Shamba" : "Farm dashboard"}</h1>
            <p className="hint" style={{ margin: 0 }}>
              {lang === "sw"
                ? "Ushauri wa mazao, hali ya hewa na soko"
                : "Crop health, weather and market guidance"}
            </p>
          </div>

          <div className="topbar-actions">
            <button
              type="button"
              className="lang-btn"
              onClick={() => setLang((prev) => (prev === "en" ? "sw" : "en"))}
            >
              {lang === "en" ? "Kiswahili" : "English"}
            </button>
            <span className={`badge ${backend === "offline" ? "offline" : ""}`}>
              {backend === "offline"
                ? `Offline${queuedCount > 0 ? ` (${queuedCount} queued)` : ""}`
                : `Backend: ${backend}`}
            </span>
          </div>
        </header>

        <section className="card" id="weather">
          <div className="card-head">
            <div>
              <h2>{lang === "sw" ? "Utabiri wa Siku 5" : "5-day outlook"}</h2>
              <p className="hint">
                {farm.location
                  ? farm.location
                  : lang === "sw"
                  ? "Weka eneo la shamba lako ili kupata utabiri wa hali ya hewa"
                  : "Set your farm location in My Farm and connect the backend to load weather"}
              </p>
            </div>
          </div>
          {forecast.length > 0 ? (
            <div className="forecast">
              {forecast.map((d) => (
                <div className="day" key={d.day}>
                  {d.day}
                  <strong>{d.temp}°C</strong>
                  <span>{d.rain}% rain</span>
                </div>
              ))}
            </div>
          ) : (
            <p className="hint" style={{ margin: 0 }}>
              {lang === "sw"
                ? "Hakuna data ya utabiri bado."
                : "No forecast data loaded yet."}
            </p>
          )}
        </section>

        <section className="card" id="advisor">
          <div className="card-head">
            <div>
              <h2>{lang === "sw" ? "Mshauri wa Mazao (AI)" : "Crop advisor"}</h2>
              <p className="hint">
                {lang === "sw"
                  ? "Pakia picha ya jani, rekodi sauti, au andika swali lako"
                  : "Upload a leaf photo, record voice, or ask about planting, pests and weather"}
              </p>
            </div>

            <div className="crop-picker">
              <label htmlFor="crop-select" className="hint" style={{ margin: 0 }}>
                {lang === "sw" ? "Zao:" : "Crop:"}
              </label>
              <select
                id="crop-select"
                value={selectedCrop}
                onChange={(e) => setSelectedCrop(e.target.value)}
                className="select-input"
              >
                <option value="">
                  {lang === "sw" ? "-- Chagua zao --" : "-- Select crop --"}
                </option>
                {cropChoices.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="chat" aria-live="polite">
            {messages.map((m) => (
              <div key={m.id} className={`msg ${m.role}`}>
                {m.imageUrl && (
                  <img src={m.imageUrl} alt="Uploaded crop leaf" className="msg-image" />
                )}
                <p className="msg-text">{m.text}</p>

                {m.diagnosis && (
                  <div className="diag-box">
                    <div className="diag-meta">
                      <strong>
                        {m.diagnosis.crop}
                        {m.diagnosis.condition ? ` — ${m.diagnosis.condition}` : ""}
                      </strong>
                      {m.diagnosis.confidence > 0 && (
                        <span className="conf-pill">
                          {Math.round(m.diagnosis.confidence * 100)}%{" "}
                          {lang === "sw" ? "uhakika" : "confidence"}
                        </span>
                      )}
                    </div>

                    {m.diagnosis.escalateToExpert && (
                      <div className="escalation-alert" role="alert">
                        <strong>
                          {lang === "sw"
                            ? "Rufaa kwa Mtaalamu wa Kilimo:"
                            : "Expert Escalation Triggered:"}
                        </strong>{" "}
                        {m.diagnosis.escalationReason}
                      </div>
                    )}

                    <ul className="diag-list">
                      {m.diagnosis.prevention && (
                        <li>
                          <strong>{lang === "sw" ? "Kinga:" : "Prevention:"}</strong>{" "}
                          {m.diagnosis.prevention}
                        </li>
                      )}
                      {m.diagnosis.weatherTip && (
                        <li>
                          <strong>{lang === "sw" ? "Hali ya Hewa:" : "Weather:"}</strong>{" "}
                          {m.diagnosis.weatherTip}
                        </li>
                      )}
                      {m.diagnosis.marketTip && (
                        <li>
                          <strong>{lang === "sw" ? "Soko:" : "Market:"}</strong>{" "}
                          {m.diagnosis.marketTip}
                        </li>
                      )}
                    </ul>

                    <div className="diag-actions">
                      <button
                        type="button"
                        className="mini-btn"
                        onClick={() => speakText(m.text)}
                      >
                        🔊 {lang === "sw" ? "Sikiliza" : "Listen"}
                      </button>
                    </div>
                  </div>
                )}

                {m.queuedOffline && (
                  <div className="diag-actions" style={{ marginTop: ".4rem" }}>
                    <span className="hint" style={{ margin: 0 }}>
                      {lang === "sw"
                        ? "Imehifadhiwa nje ya mtandao"
                        : "Queued offline — pending backend sync"}
                    </span>
                  </div>
                )}
              </div>
            ))}
          </div>

          {imagePreview && (
            <div className="attachment-bar">
              <img src={imagePreview} alt="Leaf preview" className="thumb" />
              <span className="hint" style={{ margin: 0 }}>
                {imageFile?.name}
              </span>
              <button type="button" className="mini-btn" onClick={clearAttachments}>
                ✕
              </button>
            </div>
          )}

          {audioBlob && !imagePreview && (
            <div className="attachment-bar">
              <span className="hint" style={{ margin: 0 }}>
                🎙️ {lang === "sw" ? "Sauti iko tayari kutumwa" : "Voice note attached"}
              </span>
              <button type="button" className="mini-btn" onClick={clearAttachments}>
                ✕
              </button>
            </div>
          )}

          <form className="composer" onSubmit={send}>
            <input
              ref={fileInputRef}
              type="file"
              accept="image/*"
              capture="environment"
              onChange={handleImageSelect}
              hidden
            />
            <button
              type="button"
              className="tool-btn"
              onClick={() => fileInputRef.current?.click()}
              title={lang === "sw" ? "Pakia picha ya jani" : "Upload leaf photo"}
            >
              📷 {lang === "sw" ? "Picha" : "Photo"}
            </button>
            <button
              type="button"
              className={`tool-btn ${isRecording ? "recording" : ""}`}
              onClick={toggleRecording}
              title={lang === "sw" ? "Rekodi sauti" : "Record voice"}
            >
              🎙️ {isRecording ? (lang === "sw" ? "Simama" : "Stop") : lang === "sw" ? "Sauti" : "Voice"}
            </button>
            <input
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              placeholder={
                lang === "sw"
                  ? "Andika swali lako hapa..."
                  : "Type your crop question here..."
              }
              aria-label="Message the advisor"
            />
            <button type="submit" disabled={isSending}>
              {isSending ? "..." : lang === "sw" ? "Tuma" : "Send"}
            </button>
          </form>
        </section>

        <section className="card" id="calendar">
          <h2>{lang === "sw" ? "Kalenda Mahiri ya Kilimo" : "Smart farming calendar"}</h2>
          <p className="hint">
            {lang === "sw"
              ? "Ratiba inayozingatia hali ya hewa na hatua ya mazao"
              : "Weather-aware planting, spraying and harvest tasks"}
          </p>
          {calendar.length > 0 ? (
            <div className="calendar-list">
              {calendar.map((item, idx) => (
                <div className="calendar-item" key={idx}>
                  <div>
                    <div className="calendar-top">
                      <strong>{item.date}</strong>
                      <span className="crop-tag">{item.crop}</span>
                      <span className={`priority-tag ${item.priority.toLowerCase()}`}>
                        {item.priority}
                      </span>
                    </div>
                    <p className="calendar-title">{item.task}</p>
                    <p className="hint" style={{ margin: 0 }}>
                      {item.notes}
                    </p>
                  </div>
                  <button
                    type="button"
                    className="mini-btn"
                    onClick={() => speakText(`${item.crop}: ${item.task}. ${item.notes}`)}
                  >
                    🔊
                  </button>
                </div>
              ))}
            </div>
          ) : (
            <p className="hint" style={{ margin: 0 }}>
              {lang === "sw"
                ? "Hifadhi wasifu wa shamba lako na uunganishe seva ili kuona ratiba."
                : "Save your farm profile and connect the backend to generate your schedule."}
            </p>
          )}
        </section>

        <section className="card" id="farm">
          <div className="card-head">
            <div>
              <h2>{lang === "sw" ? "Wasifu wa Shamba Langu" : "My farm profile"}</h2>
              <p className="hint">
                {lang === "sw"
                  ? "Jaza taarifa za shamba lako hapa chini"
                  : "Enter your farm details below to personalize advisories"}
              </p>
            </div>
            {farmSavedBanner && (
              <span className="badge">{lang === "sw" ? "Imehifadhiwa" : "Saved"}</span>
            )}
          </div>

          <form className="farm-form" onSubmit={handleSaveFarm}>
            <div className="farm-grid">
              <label className="field">
                <span>{lang === "sw" ? "Jina la Mkulima" : "Farmer name"}</span>
                <input
                  value={farm.farmerName}
                  placeholder={lang === "sw" ? "Weka jina lako" : "Enter farmer name"}
                  onChange={(e) => setFarm({ ...farm, farmerName: e.target.value })}
                />
              </label>
              <label className="field">
                <span>{lang === "sw" ? "Eneo / Kata" : "Location / Ward"}</span>
                <input
                  value={farm.location}
                  placeholder={lang === "sw" ? "Weka eneo la shamba" : "Enter farm location"}
                  onChange={(e) => setFarm({ ...farm, location: e.target.value })}
                />
              </label>
              <label className="field">
                <span>{lang === "sw" ? "Ukubwa (Ekari)" : "Size (Acres)"}</span>
                <input
                  type="number"
                  step="0.5"
                  min="0"
                  value={farm.acreage}
                  placeholder={lang === "sw" ? "Mfano: 2.0" : "e.g. 2.0"}
                  onChange={(e) => setFarm({ ...farm, acreage: e.target.value })}
                />
              </label>
            </div>

            <div className="field" style={{ marginTop: ".75rem" }}>
              <span>{lang === "sw" ? "Mazao unayolima" : "Active crops"}</span>
              <div className="chip-row">
                {CROP_OPTIONS.map((crop) => {
                  const active = farm.crops.includes(crop);
                  return (
                    <button
                      type="button"
                      key={crop}
                      className={`chip ${active ? "active" : ""}`}
                      onClick={() => toggleFarmCrop(crop)}
                    >
                      {crop}
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="diag-actions" style={{ marginTop: ".9rem" }}>
              <button type="submit" className="save-btn" style={{ marginTop: 0 }}>
                {lang === "sw" ? "Hifadhi Wasifu" : "Save farm profile"}
              </button>
              <button type="button" className="mini-btn" onClick={handleResetProfile}>
                {lang === "sw" ? "Futa Taarifa" : "Clear fields"}
              </button>
            </div>
          </form>
        </section>

        <footer className="footer">&copy; 2026 Shamba Hai. All rights reserved.</footer>
      </main>
    </div>
  );
}

export default App;