import { type ChangeEvent, type ReactNode, useCallback, useEffect, useState } from "react";
import "./App.css";

interface ImageTelemetry {
  width: number;
  height: number;
  green_pct: number;
  yellow_pct: number;
  brown_dark_pct: number;
  white_pale_pct: number;
}

interface RoutingDecision {
  selected_agent: string;
  secondary_agents: string[];
  confidence: number;
  matched_keywords: string[];
  detected_language: "en" | "sw";
  extracted_crop: string | null;
  extracted_location: string | null;
}

interface AgentResult {
  agent_name: string;
  language: "en" | "sw";
  answer: string;
  recommendations: string[];
  alerts: string[];
  apis_used: string[];
}

interface OrchestratorResponse {
  query: string;
  language: "en" | "sw";
  routing: RoutingDecision;
  primary_result: AgentResult;
  answer: string;
}

interface ChatTurn {
  id: number;
  role: "user" | "assistant";
  text: string;
  imagePreview?: string;
  imageName?: string;
  response?: OrchestratorResponse;
}

interface AgentInfo {
  name: string;
  description_en: string;
  description_sw: string;
}

interface StorageFacility {
  id: number;
  name: string;
  facility_type: string;
  capacity_kg: number;
  used_kg: number;
  utilization_pct: number;
  current_temp_c: number;
  target_temp_c: number;
  current_humidity_pct: number;
}

interface InventoryItem {
  id: number;
  crop: string;
  variety: string;
  quantity_kg: number;
  facility_name: string;
  risk_level: "LOW" | "MEDIUM" | "HIGH";
  days_until_expiry: number;
}

interface StorageSummary {
  total_used_kg: number;
  total_capacity_kg: number;
  overall_utilization_pct: number;
  estimated_stock_value_kes: number;
}

const SAMPLE_PROMPTS = [
  { label: "[Crop] Avocado & Cassava (EN)", text: "Which avocado varieties and climate fit Murang'a?" },
  { label: "[Planting] Groundnuts & Spacing (EN)", text: "How to plant groundnuts, spacing, depth and intercropping" },
  { label: "[Ushauri] Kupanda Vitunguu (SW)", text: "Jinsi ya kupanda vitunguu, nafasi na ratiba ya mbolea" },
  { label: "[Ghala] Hali ya ghala (SW)", text: "Angalia hali ya ghala na akiba ya mazao yangu" },
  { label: "[Market] Bean prices (EN)", text: "What is the market price of beans in Nairobi?" },
  { label: "[Hewa] Utabiri wa mvua (SW)", text: "Utabiri wa hali ya hewa na mvua Eldoret wiki hii" },
  { label: "[Pest] Armyworm triage (EN)", text: "My maize leaves have holes and fall armyworm damage" },
  { label: "[Udongo] Soil & irrigation (SW)", text: "Kipimo cha udongo pH na umwagiliaji wa viazi Arusha" },
];

function renderInlineMarkdown(text: string): ReactNode[] {
  const parts = text.split(/(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)/g);
  return parts.map((part, idx) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return <strong key={idx}>{part.slice(2, -2)}</strong>;
    }
    if (part.startsWith("`") && part.endsWith("`") && part.length > 2) {
      return <code key={idx}>{part.slice(1, -1)}</code>;
    }
    if (part.startsWith("*") && part.endsWith("*") && part.length > 2) {
      return <em key={idx}>{part.slice(1, -1)}</em>;
    }
    return <span key={idx}>{part}</span>;
  });
}

function FormattedAnswer({ content }: { content: string }) {
  const lines = content.split("\n");
  const blocks: ReactNode[] = [];
  let listBuffer: string[] = [];

  const flushList = (keyPrefix: number) => {
    if (listBuffer.length === 0) return;
    blocks.push(
      <ul key={`ul-${keyPrefix}`} className="chat-list">
        {listBuffer.map((item, idx) => (
          <li key={idx}>{renderInlineMarkdown(item)}</li>
        ))}
      </ul>
    );
    listBuffer = [];
  };

  lines.forEach((rawLine, idx) => {
    const line = rawLine.trim();
    if (!line) {
      flushList(idx);
      return;
    }
    if (line === "---") {
      flushList(idx);
      blocks.push(<hr key={`hr-${idx}`} className="chat-divider" />);
      return;
    }
    if (line.startsWith("- ") || line.startsWith("• ") || line.startsWith("* ")) {
      listBuffer.push(line.slice(2).trim());
      return;
    }
    flushList(idx);
    if ((line.startsWith("**") && line.endsWith("**") && line.indexOf("**", 2) === line.length - 2) || line.startsWith("### ")) {
      const headingText = line.startsWith("### ") ? line.slice(4) : line.slice(2, -2);
      blocks.push(
        <h4 key={`h-${idx}`} className="chat-heading">
          {headingText}
        </h4>
      );
      return;
    }
    blocks.push(
      <p key={`p-${idx}`} className="chat-p">
        {renderInlineMarkdown(line)}
      </p>
    );
  });
  flushList(lines.length);

  return <div className="formatted-answer">{blocks}</div>;
}

async function computeImageTelemetry(dataUrl: string): Promise<ImageTelemetry> {
  return new Promise((resolve) => {
    const img = new Image();
    img.onload = () => {
      const targetW = Math.min(img.width, 96);
      const targetH = Math.min(img.height, 96);
      const canvas = document.createElement("canvas");
      canvas.width = targetW;
      canvas.height = targetH;
      const ctx = canvas.getContext("2d");
      if (!ctx) {
        resolve({ width: img.width, height: img.height, green_pct: 50, yellow_pct: 10, brown_dark_pct: 10, white_pale_pct: 10 });
        return;
      }
      ctx.drawImage(img, 0, 0, targetW, targetH);
      const pixels = ctx.getImageData(0, 0, targetW, targetH).data;
      const total = targetW * targetH;
      let green = 0;
      let yellow = 0;
      let brownDark = 0;
      let whitePale = 0;

      for (let i = 0; i < pixels.length; i += 4) {
        const r = pixels[i];
        const g = pixels[i + 1];
        const b = pixels[i + 2];
        if (r > 205 && g > 205 && b > 205) {
          whitePale++;
        } else if (r > 140 && g > 125 && b < 95 && r >= g - 15) {
          yellow++;
        } else if (g > r + 10 && g > b + 10) {
          green++;
        } else if ((r < 95 && g < 85 && b < 85) || (r > g + 18 && g > b && r < 165)) {
          brownDark++;
        }
      }
      const pct = (count: number) => Math.round((count / Math.max(total, 1)) * 1000) / 10;
      resolve({
        width: img.width,
        height: img.height,
        green_pct: pct(green),
        yellow_pct: pct(yellow),
        brown_dark_pct: pct(brownDark),
        white_pale_pct: pct(whitePale),
      });
    };
    img.onerror = () => {
      resolve({ width: 0, height: 0, green_pct: 0, yellow_pct: 0, brown_dark_pct: 0, white_pale_pct: 0 });
    };
    img.src = dataUrl;
  });
}

function App() {
  const [query, setQuery] = useState("");
  const [language, setLanguage] = useState<"" | "en" | "sw">("");
  const [location, setLocation] = useState("Nakuru, Kenya");
  const [currency, setCurrency] = useState("KES");
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [chatHistory, setChatHistory] = useState<ChatTurn[]>([]);

  const [pendingImageB64, setPendingImageB64] = useState<string | null>(null);
  const [pendingImageName, setPendingImageName] = useState<string | null>(null);
  const [pendingImageStats, setPendingImageStats] = useState<ImageTelemetry | null>(null);

  const [agents, setAgents] = useState<AgentInfo[]>([]);
  const [facilities, setFacilities] = useState<StorageFacility[]>([]);
  const [items, setItems] = useState<InventoryItem[]>([]);
  const [summary, setSummary] = useState<StorageSummary | null>(null);

  const [addCrop, setAddCrop] = useState("maize");
  const [addQty, setAddQty] = useState("250");
  const [addMoisture, setAddMoisture] = useState("12.5");
  const [addFacilityId, setAddFacilityId] = useState("1");
  const [stockMsg, setStockMsg] = useState<string | null>(null);

  const loadStorage = useCallback(async () => {
    try {
      const [facRes, invRes] = await Promise.all([
        fetch("/api/storage/facilities"),
        fetch("/api/inventory"),
      ]);
      if (facRes.ok && invRes.ok) {
        const facData = await facRes.json();
        const invData = await invRes.json();
        setFacilities(facData.facilities || []);
        setSummary(facData.summary || null);
        setItems(invData.items || []);
      }
    } catch {
      // Backend may not be running yet during static preview
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    async function initDashboard() {
      try {
        const [agRes, facRes, invRes] = await Promise.all([
          fetch("/api/agents"),
          fetch("/api/storage/facilities"),
          fetch("/api/inventory"),
        ]);
        if (cancelled) return;
        if (agRes.ok) {
          const agData = await agRes.json();
          if (!cancelled && agData?.agents) setAgents(agData.agents);
        }
        if (facRes.ok && invRes.ok) {
          const [facData, invData] = await Promise.all([facRes.json(), invRes.json()]);
          if (!cancelled) {
            setFacilities(facData.facilities || []);
            setSummary(facData.summary || null);
            setItems(invData.items || []);
          }
        }
      } catch {
        // Backend may not be running yet during static preview
      }
    }
    void initDashboard();
    return () => {
      cancelled = true;
    };
  }, []);

  function handleImageSelect(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = async () => {
      const dataUrl = String(reader.result || "");
      const stats = await computeImageTelemetry(dataUrl);
      setPendingImageB64(dataUrl);
      setPendingImageName(file.name);
      setPendingImageStats(stats);
    };
    reader.readAsDataURL(file);
    e.target.value = "";
  }

  function clearPendingImage() {
    setPendingImageB64(null);
    setPendingImageName(null);
    setPendingImageStats(null);
  }

  async function askAI(overrideQuery?: string) {
    const q = (overrideQuery ?? query).trim();
    if (!q && !pendingImageB64) return;

    const attachedB64 = pendingImageB64;
    const attachedName = pendingImageName;
    const attachedStats = pendingImageStats;
    const displayText = q || (language === "sw" ? "Tambua picha hii ya zao" : "Identify this uploaded plant/crop photo");

    setChatHistory((prev) => [
      ...prev,
      {
        id: Date.now(),
        role: "user",
        text: displayText,
        imagePreview: attachedB64 || undefined,
        imageName: attachedName || undefined,
      },
    ]);
    setQuery("");
    clearPendingImage();
    setLoading(true);
    setErrorMsg(null);

    try {
      const res = await fetch("/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          query: q,
          language: language || null,
          location: location.trim() || null,
          currency,
          image_base64: attachedB64,
          image_filename: attachedName,
          image_stats: attachedStats,
        }),
      });
      if (!res.ok) {
        throw new Error(`Server returned ${res.status}`);
      }
      const data: OrchestratorResponse = await res.json();
      setChatHistory((prev) => [
        ...prev,
        {
          id: Date.now() + 1,
          role: "assistant",
          text: data.answer,
          response: data,
        },
      ]);
      if (data.routing.selected_agent === "inventory_agent") {
        loadStorage();
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Request failed");
    } finally {
      setLoading(false);
    }
  }

  async function handleAddStock() {
    setStockMsg(null);
    try {
      const res = await fetch("/api/inventory", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          crop: addCrop.trim(),
          quantity_kg: Number(addQty),
          moisture_pct: Number(addMoisture),
          facility_id: Number(addFacilityId),
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        setStockMsg(data.detail || "Failed to add stock");
      } else {
        setStockMsg(`Stored ${addQty} kg of ${addCrop} in ${data.item.facility_name}.`);
        loadStorage();
      }
    } catch {
      setStockMsg("Unable to reach backend /api/inventory");
    }
  }

  return (
    <div className="shamba-shell">
      <header className="shamba-header">
        <div>
          <h1>Shamba Hai — Farmer Intelligent AI (EN / SW)</h1>
          <p>8 Specialized Agents &bull; Image Identification &bull; 24+ Crops &bull; Storage Management</p>
        </div>
        <div className="shamba-controls">
          <select
            className="shamba-select"
            aria-label="Language"
            value={language}
            onChange={(e) => setLanguage(e.target.value as "" | "en" | "sw")}
          >
            <option value="">Auto (EN / SW)</option>
            <option value="en">English (EN)</option>
            <option value="sw">Kiswahili (SW)</option>
          </select>
          <input
            className="shamba-input"
            aria-label="Location"
            value={location}
            onChange={(e) => setLocation(e.target.value)}
            placeholder="Location (e.g. Nakuru)"
          />
          <select
            className="shamba-select"
            aria-label="Currency"
            value={currency}
            onChange={(e) => setCurrency(e.target.value)}
          >
            <option value="KES">KES</option>
            <option value="TZS">TZS</option>
            <option value="UGX">UGX</option>
            <option value="RWF">RWF</option>
            <option value="USD">USD</option>
          </select>
        </div>
      </header>

      <main className="shamba-grid">
        <section className="shamba-card" id="section1">
          <h2>
            <span>Ask Shamba Hai AI</span>
            <span className="muted-meta" style={{ marginTop: 0 }}>
              {agents.length || 8} Agents Ready
            </span>
          </h2>

          <div className="chat-feed">
            {chatHistory.length === 0 && (
              <div className="chat-bubble assistant">
                <FormattedAnswer
                  content={
                    "**Karibu Shamba Hai!**\n" +
                    "- Ask any farming question in **English** or **Kiswahili** across **24+ crops**.\n" +
                    "- Upload a leaf, crop, or pest photo using **Upload Photo** for visual triage (`image_id_agent`)."
                  }
                />
              </div>
            )}

            {chatHistory.map((turn) =>
              turn.role === "user" ? (
                <div key={turn.id} className="chat-bubble user">
                  <strong>You:</strong> {turn.text}
                  {turn.imagePreview && (
                    <img src={turn.imagePreview} alt={turn.imageName || "Uploaded plant"} className="chat-user-img" />
                  )}
                </div>
              ) : (
                <div key={turn.id} className="chat-bubble assistant">
                  {turn.response && (
                    <div className="routing-box">
                      <span className="pill pill-agent">Agent: {turn.response.routing.selected_agent}</span>
                      <span className="pill pill-lang">Lang: {turn.response.routing.detected_language.toUpperCase()}</span>
                      <strong>Confidence: {Math.round(turn.response.routing.confidence * 100)}%</strong>
                      {turn.response.routing.secondary_agents.length > 0 && (
                        <span> | + {turn.response.routing.secondary_agents.join(", ")}</span>
                      )}
                      <div className="muted-meta" style={{ marginTop: 4 }}>
                        Keywords: <code>{turn.response.routing.matched_keywords.join(", ") || "fallback"}</code>
                        {turn.response.routing.extracted_crop && ` • Crop: ${turn.response.routing.extracted_crop}`}
                        {turn.response.routing.extracted_location && ` • Location: ${turn.response.routing.extracted_location}`}
                      </div>
                    </div>
                  )}

                  {turn.response?.primary_result.alerts?.map((a, idx) => (
                    <div key={idx} className="alert-banner">
                      {a}
                    </div>
                  ))}

                  <FormattedAnswer content={turn.text} />

                  {turn.response && turn.response.primary_result.recommendations.length > 0 && (
                    <div className="recs-box">
                      <strong>{turn.response.language === "sw" ? "Mapendekezo:" : "Key Recommendations:"}</strong>
                      <ul>
                        {turn.response.primary_result.recommendations.map((rec, i) => (
                          <li key={i}>{rec}</li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {turn.response && (
                    <div className="muted-meta">
                      APIs used: {turn.response.primary_result.apis_used.join(" | ")}
                    </div>
                  )}
                </div>
              )
            )}

            {loading && (
              <div className="chat-bubble assistant">
                <em>Querying specialized agent &amp; free public APIs...</em>
              </div>
            )}
          </div>

          {errorMsg && <div className="alert-banner">{errorMsg}</div>}

          {pendingImageB64 && (
            <div className="image-preview-bar">
              <img src={pendingImageB64} alt="Pending upload" className="image-preview-thumb" />
              <div style={{ flex: 1 }}>
                <strong>{pendingImageName}</strong>
                {pendingImageStats && (
                  <div className="muted-meta" style={{ marginTop: 2 }}>
                    {pendingImageStats.width}x{pendingImageStats.height}px &bull; Green {pendingImageStats.green_pct}% &bull;
                    Yellow {pendingImageStats.yellow_pct}% &bull; Dark/Brown {pendingImageStats.brown_dark_pct}%
                  </div>
                )}
              </div>
              <button className="shamba-btn chip" onClick={clearPendingImage}>
                Remove
              </button>
            </div>
          )}

          <div className="ask-row">
            <input
              className="shamba-input ask-text-input"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && askAI()}
              placeholder="Ask in EN or SW, or attach a plant photo..."
            />
            <label className="shamba-btn upload-label">
              Upload Photo
              <input type="file" accept="image/*" hidden onChange={handleImageSelect} />
            </label>
            <button className="shamba-btn primary" onClick={() => askAI()} disabled={loading}>
              {loading ? "Thinking..." : "Send"}
            </button>
          </div>

          <div className="chips-row">
            {SAMPLE_PROMPTS.map((p) => (
              <button key={p.label} className="shamba-btn chip" onClick={() => askAI(p.text)}>
                {p.label}
              </button>
            ))}
          </div>

          <h2 style={{ marginTop: 18 }}>Specialized Agents</h2>
          <div className="agents-grid">
            {agents.map((a) => (
              <div key={a.name} className="agent-card">
                <strong>{a.name}</strong>
                <div className="muted-meta" style={{ marginTop: 4 }}>
                  {language === "sw" ? a.description_sw : a.description_en}
                </div>
              </div>
            ))}
          </div>
        </section>

        <section className="shamba-card" id="section2">
          <h2>
            <span>Inventory &amp; Storage Management</span>
            <button className="shamba-btn chip" onClick={loadStorage}>
              Refresh
            </button>
          </h2>

          {summary && (
            <div className="muted-meta" style={{ marginBottom: 10, marginTop: 0 }}>
              Capacity used:{" "}
              <strong>
                {summary.total_used_kg} / {summary.total_capacity_kg} kg ({summary.overall_utilization_pct}%)
              </strong>{" "}
              &bull; Value: <strong>KES {summary.estimated_stock_value_kes.toLocaleString()}</strong>
            </div>
          )}

          {facilities.map((f) => (
            <div key={f.id} className="facility-card">
              <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.86rem" }}>
                <strong>{f.name}</strong>
                <span>
                  {f.used_kg} / {f.capacity_kg} kg ({f.utilization_pct}%)
                </span>
              </div>
              <div className="progress-track">
                <div className="progress-fill" style={{ width: `${Math.min(f.utilization_pct, 100)}%` }} />
              </div>
              <div className="muted-meta" style={{ marginTop: 0 }}>
                {f.facility_type} &bull; {f.current_temp_c}°C (target {f.target_temp_c}°C) &bull;{" "}
                {f.current_humidity_pct}% RH
              </div>
            </div>
          ))}

          <h2 style={{ marginTop: 14 }}>Stored Crop Batches (FEFO)</h2>
          <div style={{ overflowX: "auto" }}>
            <table className="inv-table">
              <thead>
                <tr>
                  <th>Crop</th>
                  <th>Qty</th>
                  <th>Facility</th>
                  <th>Risk</th>
                  <th>Days</th>
                </tr>
              </thead>
              <tbody>
                {items.map((it) => (
                  <tr key={it.id}>
                    <td>
                      <strong>{it.crop}</strong>
                      <div className="muted-meta" style={{ marginTop: 0 }}>
                        {it.variety}
                      </div>
                    </td>
                    <td>{it.quantity_kg} kg</td>
                    <td>{it.facility_name}</td>
                    <td>
                      <span className={`pill pill-${it.risk_level}`}>{it.risk_level}</span>
                    </td>
                    <td>{it.days_until_expiry}d</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <h2 style={{ marginTop: 16 }}>Quick Add Harvest Batch</h2>
          <div className="form-grid">
            <input
              className="shamba-input"
              value={addCrop}
              onChange={(e) => setAddCrop(e.target.value)}
              placeholder="Crop (e.g. maize)"
            />
            <input
              className="shamba-input"
              type="number"
              value={addQty}
              onChange={(e) => setAddQty(e.target.value)}
              placeholder="Quantity (kg)"
            />
            <input
              className="shamba-input"
              type="number"
              step="0.1"
              value={addMoisture}
              onChange={(e) => setAddMoisture(e.target.value)}
              placeholder="Moisture %"
            />
            <select
              className="shamba-select"
              value={addFacilityId}
              onChange={(e) => setAddFacilityId(e.target.value)}
            >
              {facilities.map((f) => (
                <option key={f.id} value={f.id}>
                  {f.name}
                </option>
              ))}
            </select>
          </div>
          <button className="shamba-btn primary" style={{ width: "100%", marginTop: 10 }} onClick={handleAddStock}>
            Store Harvest Batch
          </button>
          {stockMsg && <div className="muted-meta">{stockMsg}</div>}
        </section>
      </main>

      <footer className="dashboard-footer">
        <p>&copy; 2026 Shamba Hai. All rights reserved.</p>
      </footer>
    </div>
  );
}

export default App;
