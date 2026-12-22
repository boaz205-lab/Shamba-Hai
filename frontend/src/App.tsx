import { type ChangeEvent, type FormEvent, type ReactNode, useCallback, useEffect, useRef, useState } from "react";
import FarmRecords from "./components/FarmRecords";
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
  extracted_crops?: string[];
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
  clarity_score?: number;
  needs_clarification?: boolean;
  follow_up_questions?: string[];
}

interface FarmStartupConfig {
  location: string;
  lat: number;
  lon: number;
  currency: string;
  language: "auto" | "en" | "sw";
  farm_type: string;
  custom_prompt_context: string;
  starter_prompt: string;
  configured_on_startup: boolean;
}

interface ChatTurn {
  id: number;
  role: "user" | "assistant";
  text: string;
  imagePreview?: string;
  imageName?: string;
  response?: OrchestratorResponse;
}

interface ChatSession {
  id: string;
  title: string;
  updatedAt: number;
  turns: ChatTurn[];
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

interface RealtimeIdResult {
  crop: string;
  crop_label: string;
  finding: string;
  severity: "LOW" | "MEDIUM" | "HIGH";
  recommendation: string;
  inference_ms: number;
  top_predictions: Array<{ label: string; confidence: number }>;
  species_predictions: Array<{ species: string; family?: string; confidence: number }>;
  species_model_active: boolean;
}

const MAX_IMAGE_BYTES = 5 * 1024 * 1024;
const LOCAL_CONFIG_KEY = "shamba_hai_farm_config";
const LOCAL_CHAT_SESSIONS_KEY = "shamba_hai_chat_sessions";
const LOCAL_THEME_KEY = "shamba_hai_theme";

const FARM_TYPE_OPTIONS = [
  { value: "Mixed Crops", en: "Mixed Crops", sw: "Mazao Mchanganyiko" },
  { value: "Cereals & Grains", en: "Cereals & Grains (Maize, Rice, Sorghum)", sw: "Nafaka (Mahindi, Mpunga, Mtama)" },
  { value: "Horticulture & Vegetables", en: "Horticulture (Tomatoes, Onions, Kale)", sw: "Mboga na Matunda" },
  { value: "Cash & Tree Crops", en: "Cash & Tree Crops (Coffee, Tea, Avocado)", sw: "Mazao ya Biashara & Miti" },
  { value: "Dairy & Poultry", en: "Dairy Cattle & Poultry", sw: "Mifugo (Ng'ombe wa Maziwa & Kuku)" },
  { value: "Dryland / Arid Farming", en: "Dryland / Arid Farming", sw: "Kilimo cha Ukame" },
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

function SidebarIcon() {
  return (
    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <rect x="3" y="3" width="18" height="18" rx="2" />
      <line x1="9" y1="3" x2="9" y2="21" />
    </svg>
  );
}

function CloseIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <line x1="18" y1="6" x2="6" y2="18" />
      <line x1="6" y1="6" x2="18" y2="18" />
    </svg>
  );
}

function HistoryIcon() {
  return (
    <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <circle cx="12" cy="12" r="9" />
      <polyline points="12 7 12 12 15 14" />
    </svg>
  );
}

function InventoryIcon() {
  return (
    <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M3 9l9-6 9 6v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z" />
      <polyline points="9 22 9 12 15 12 15 22" />
    </svg>
  );
}

function SettingsIcon() {
  return (
    <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <circle cx="12" cy="12" r="3" />
      <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z" />
    </svg>
  );
}

function ChatIcon() {
  return (
    <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
    </svg>
  );
}

function SendIcon() {
  return (
    <svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M12 19V5" />
      <path d="m5 12 7-7 7 7" />
    </svg>
  );
}

function LeafIcon() {
  return (
    <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#22c55e" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.48 19 2c1 2 2 4.18 2 8 0 5.5-4.78 10-10 10Z" />
      <path d="M2 21c0-3 1.85-5.36 5.08-6C9.5 14.52 12 13 13 12" />
    </svg>
  );
}

function SunIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <circle cx="12" cy="12" r="4" />
      <path d="M12 2v2" />
      <path d="M12 20v2" />
      <path d="m4.93 4.93 1.41 1.41" />
      <path d="m17.66 17.66 1.41 1.41" />
      <path d="M2 12h2" />
      <path d="M20 12h2" />
      <path d="m6.34 17.66-1.41 1.41" />
      <path d="m19.07 4.93-1.41 1.41" />
    </svg>
  );
}

function MoonIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z" />
    </svg>
  );
}

function GlobeIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <circle cx="12" cy="12" r="10" />
      <path d="M2 12h20" />
      <path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z" />
    </svg>
  );
}

function ImageGalleryIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <rect x="3" y="3" width="18" height="18" rx="3" />
      <circle cx="8.5" cy="8.5" r="1.5" />
      <polyline points="21 15 16 10 5 21" />
    </svg>
  );
}

function UploadPhotoIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z" />
      <circle cx="12" cy="13" r="4" />
    </svg>
  );
}

function LiveScanIcon() {
  return (
    <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M3 7V5a2 2 0 0 1 2-2h2" />
      <path d="M17 3h2a2 2 0 0 1 2 2v2" />
      <path d="M21 17v2a2 2 0 0 1-2 2h-2" />
      <path d="M7 21H5a2 2 0 0 1-2-2v-2" />
      <line x1="7" y1="12" x2="17" y2="12" />
    </svg>
  );
}

function App() {
  const [sidebarTab, setSidebarTab] = useState<"history" | "settings">("history");
  const [activePage, setActivePage] = useState<"chat" | "inventory" | "farm-records">("chat");
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [isDesktopViewport, setIsDesktopViewport] = useState(() => window.matchMedia("(min-width: 769px)").matches);
  const [composerDocked, setComposerDocked] = useState(false);
  const [theme, setTheme] = useState<"light" | "dark">(() => {
    try {
      const saved = localStorage.getItem(LOCAL_THEME_KEY);
      if (saved === "light" || saved === "dark") return saved;
    } catch {
      // Ignore
    }
    return "light";
  });

  const [query, setQuery] = useState("");
  const [language, setLanguage] = useState<"auto" | "en" | "sw">("auto");
  const [location, setLocation] = useState("Nakuru, Kenya");
  const [lat, setLat] = useState<number>(-0.3031);
  const [lon, setLon] = useState<number>(36.08);
  const lastSavedLocationRef = useRef<string>("Nakuru, Kenya");
  const [currency, setCurrency] = useState("KES");
  const [farmType, setFarmType] = useState("Mixed Crops");
  const [customPromptContext, setCustomPromptContext] = useState("");
  const [starterPrompt, setStarterPrompt] = useState("");
  const [setupStatus, setSetupStatus] = useState<string | null>(null);
  const [savingSetup, setSavingSetup] = useState(false);

  const [loading, setLoading] = useState(false);
  const [progressStage, setProgressStage] = useState(0);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [backendError, setBackendError] = useState<string | null>(null);
  const [chatHistory, setChatHistory] = useState<ChatTurn[]>([]);
  const latestAssistantRef = useRef<HTMLDivElement | null>(null);
  const shouldScrollToResponseRef = useRef(false);
  const [chatSessions, setChatSessions] = useState<ChatSession[]>(() => {
    try {
      const raw = localStorage.getItem(LOCAL_CHAT_SESSIONS_KEY);
      const parsed = raw ? JSON.parse(raw) : [];
      return Array.isArray(parsed) ? parsed : [];
    } catch {
      return [];
    }
  });
  const [activeSessionId, setActiveSessionId] = useState<string>(() => `chat-${Date.now()}`);
  const [replyContextQuery, setReplyContextQuery] = useState<string | null>(null);
  const composerRef = useRef<HTMLTextAreaElement | null>(null);
  const [imageMenuOpen, setImageMenuOpen] = useState(false);
  const imageMenuRef = useRef<HTMLDivElement | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const [pendingImageB64, setPendingImageB64] = useState<string | null>(null);
  const [pendingImageName, setPendingImageName] = useState<string | null>(null);
  const [pendingImageStats, setPendingImageStats] = useState<ImageTelemetry | null>(null);
  const [realtimePreview, setRealtimePreview] = useState<RealtimeIdResult | null>(null);

  const [cameraActive, setCameraActive] = useState(false);
  const [liveResult, setLiveResult] = useState<RealtimeIdResult | null>(null);
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const scanInFlightRef = useRef(false);

  const [facilities, setFacilities] = useState<StorageFacility[]>([]);
  const [items, setItems] = useState<InventoryItem[]>([]);
  const [summary, setSummary] = useState<StorageSummary | null>(null);

  const [addCrop, setAddCrop] = useState("");
  const [addQty, setAddQty] = useState("");
  const [addMoisture, setAddMoisture] = useState("");
  const [addFacilityId, setAddFacilityId] = useState("");
  const [facilityName, setFacilityName] = useState("");
  const [facilityCapacity, setFacilityCapacity] = useState("");
  const [stockMsg, setStockMsg] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  const isSw = language === "sw";
  const latestAssistantTurnId = [...chatHistory].reverse().find((turn) => turn.role === "assistant")?.id;
  const loadingProgressSteps = isSw
    ? ["Ninaelewa swali lako", "Nachagua mtaalamu anayefaa", "Ninakusanya taarifa na rasilimali husika"]
    : ["Thinking through your question", "Selecting the best agent", "Gathering relevant resources"];

  useEffect(() => {
    if (!shouldScrollToResponseRef.current) return;
    shouldScrollToResponseRef.current = false;
    latestAssistantRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [chatHistory]);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    try {
      localStorage.setItem(LOCAL_THEME_KEY, theme);
    } catch {
      // Ignore
    }
  }, [theme]);

  useEffect(() => {
    const desktopQuery = window.matchMedia("(min-width: 769px)");
    function onViewportChange(event: MediaQueryListEvent) {
      setIsDesktopViewport(event.matches);
      setSidebarOpen(false);
      setSidebarCollapsed(false);
    }
    desktopQuery.addEventListener("change", onViewportChange);
    return () => desktopQuery.removeEventListener("change", onViewportChange);
  }, []);

  useEffect(() => {
    if (!imageMenuOpen) return;
    function onDocClick(e: MouseEvent) {
      if (imageMenuRef.current && !imageMenuRef.current.contains(e.target as Node)) {
        setImageMenuOpen(false);
      }
    }
    function onEsc(e: KeyboardEvent) {
      if (e.key === "Escape") setImageMenuOpen(false);
    }
    document.addEventListener("mousedown", onDocClick);
    document.addEventListener("keydown", onEsc);
    return () => {
      document.removeEventListener("mousedown", onDocClick);
      document.removeEventListener("keydown", onEsc);
    };
  }, [imageMenuOpen]);

  async function toggleLanguage() {
    const nextLang: "en" | "sw" = language === "sw" ? "en" : "sw";
    setLanguage(nextLang);
    try {
      await fetch("/api/config", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ language: nextLang }),
      });
    } catch {
      // Non-fatal if offline
    }
  }

  const loadStorage = useCallback(async () => {
    try {
      const [facRes, invRes] = await Promise.all([
        fetch("/api/storage/facilities"),
        fetch("/api/inventory"),
      ]);
      if (!facRes.ok || !invRes.ok) {
        throw new Error(`HTTP ${facRes.status}/${invRes.status}`);
      }
      const facData = await facRes.json();
      const invData = await invRes.json();
      setFacilities(facData.facilities || []);
      setSummary(facData.summary || null);
      setItems(invData.items || []);
      setBackendError(null);
    } catch {
      setBackendError(
        isSw
          ? "Imeshindikana kuwasiliana na seva ya Shamba Hai. Hakikisha backend inafanya kazi kwenye port 8000."
          : "Cannot reach the Shamba Hai backend. Please make sure the FastAPI server is running on port 8000."
      );
    }
  }, [isSw]);

  useEffect(() => {
    let cancelled = false;
    async function initDashboard() {
      try {
        const cached = localStorage.getItem(LOCAL_CONFIG_KEY);
        if (cached) {
          const parsed: Partial<FarmStartupConfig> = JSON.parse(cached);
          if (parsed.location) setLocation(parsed.location);
          if (typeof parsed.lat === "number") setLat(parsed.lat);
          if (typeof parsed.lon === "number") setLon(parsed.lon);
          if (parsed.currency) setCurrency(parsed.currency);
          if (parsed.language) setLanguage(parsed.language);
          if (parsed.farm_type) setFarmType(parsed.farm_type);
          if (parsed.custom_prompt_context) setCustomPromptContext(parsed.custom_prompt_context);
          if (parsed.starter_prompt) {
            setStarterPrompt(parsed.starter_prompt);
            setQuery((prev) => prev || parsed.starter_prompt || "");
          }
        }
      } catch {
        // Ignore malformed localStorage
      }

      try {
        const [cfgRes, facRes, invRes] = await Promise.all([
          fetch("/api/config"),
          fetch("/api/storage/facilities"),
          fetch("/api/inventory"),
        ]);
        if (cancelled) return;

        if (cfgRes.ok) {
          const cfg: FarmStartupConfig = await cfgRes.json();
          if (!cancelled) {
            setLocation(cfg.location);
            lastSavedLocationRef.current = cfg.location;
            setLat(cfg.lat);
            setLon(cfg.lon);
            setCurrency(cfg.currency);
            setLanguage(cfg.language);
            setFarmType(cfg.farm_type || "Mixed Crops");
            setCustomPromptContext(cfg.custom_prompt_context || "");
            setStarterPrompt(cfg.starter_prompt || "");
            if (cfg.starter_prompt) {
              setQuery((prev) => prev || cfg.starter_prompt);
            }
          }
        }
        if (facRes.ok && invRes.ok) {
          const [facData, invData] = await Promise.all([facRes.json(), invRes.json()]);
          if (!cancelled) {
            setFacilities(facData.facilities || []);
            setSummary(facData.summary || null);
            setItems(invData.items || []);
            setBackendError(null);
          }
        } else if (!cancelled) {
          setBackendError("Unable to load storage data from backend.");
        }
      } catch {
        if (!cancelled) {
          setBackendError("Cannot reach the Shamba Hai backend. Please verify the FastAPI server is running on port 8000.");
        }
      }
    }
    void initDashboard();
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    function onKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape" && sidebarOpen) {
        setSidebarOpen(false);
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [sidebarOpen]);

  function useBrowserGps() {
    setSetupStatus(null);
    if (!navigator.geolocation) {
      setSetupStatus(
        isSw
          ? "Kivinjari hiki hakiauni GPS. Tafadhali andika jina la mji au lat/lon."
          : "Browser geolocation is not supported. Enter a town name or coordinates."
      );
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const newLat = Math.round(pos.coords.latitude * 10000) / 10000;
        const newLon = Math.round(pos.coords.longitude * 10000) / 10000;
        setLat(newLat);
        setLon(newLon);
        setLocation(`Farm GPS (${newLat}, ${newLon})`);
        setSetupStatus(
          isSw
            ? `GPS imepatikana (${newLat}, ${newLon}). Bonyeza Hifadhi.`
            : `GPS locked (${newLat}, ${newLon}). Click Save Settings to apply.`
        );
      },
      () => {
        setSetupStatus(
          isSw
            ? "Ruhusa ya GPS imekataliwa. Andika jina la kijiji/wilaya au lat/lon."
            : "Location permission denied. Enter your town/sub-county or lat/lon manually."
        );
      },
      { enableHighAccuracy: true, timeout: 8000 }
    );
  }

  useEffect(() => {
    if (chatHistory.length === 0) return;
    const firstUserTurn = chatHistory.find((t) => t.role === "user");
    const rawTitle = firstUserTurn?.text?.trim() || "Shamba Hai Chat";
    const title = rawTitle.length > 48 ? `${rawTitle.slice(0, 48)}…` : rawTitle;
    setChatSessions((prev) => {
      const updatedSession: ChatSession = {
        id: activeSessionId,
        title,
        updatedAt: Date.now(),
        turns: chatHistory.map((t) => ({ ...t, imagePreview: undefined })),
      };
      const next = [updatedSession, ...prev.filter((s) => s.id !== activeSessionId)].slice(0, 25);
      try {
        localStorage.setItem(LOCAL_CHAT_SESSIONS_KEY, JSON.stringify(next));
      } catch {
        // Ignore storage quota errors
      }
      return next;
    });
  }, [chatHistory, activeSessionId]);

  function startNewChat() {
    setChatHistory([]);
    setComposerDocked(false);
    setActiveSessionId(`chat-${Date.now()}`);
    setReplyContextQuery(null);
    setErrorMsg(null);
    setActivePage("chat");
  }

  function loadChatSession(session: ChatSession) {
    setActiveSessionId(session.id);
    setChatHistory(session.turns || []);
    setComposerDocked((session.turns || []).length > 0);
    setReplyContextQuery(null);
    setErrorMsg(null);
    setActivePage("chat");
    setSidebarOpen(false);
  }

  function deleteChatSession(sessionId: string) {
    setChatSessions((prev) => {
      const next = prev.filter((s) => s.id !== sessionId);
      try {
        localStorage.setItem(LOCAL_CHAT_SESSIONS_KEY, JSON.stringify(next));
      } catch {
        // Ignore
      }
      return next;
    });
    if (sessionId === activeSessionId) {
      startNewChat();
    }
  }

  async function saveStartupSetup(e: FormEvent) {
    e.preventDefault();
    setSavingSetup(true);
    setSetupStatus(null);

    const trimmedLocation = location.trim() || "Nakuru, Kenya";
    const locationChanged = trimmedLocation.toLowerCase() !== lastSavedLocationRef.current.trim().toLowerCase();

    const payload = {
      location: trimmedLocation,
      lat: !locationChanged && Number.isFinite(lat) ? lat : null,
      lon: !locationChanged && Number.isFinite(lon) ? lon : null,
      currency,
      language,
      farm_type: farmType,
      custom_prompt_context: customPromptContext.trim(),
      starter_prompt: starterPrompt.trim(),
      geocode_if_location_only: true,
    };

    try {
      const res = await fetch("/api/config", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const saved: FarmStartupConfig = await res.json();
      setLocation(saved.location);
      lastSavedLocationRef.current = saved.location;
      setLat(saved.lat);
      setLon(saved.lon);
      setCurrency(saved.currency);
      setLanguage(saved.language);
      setFarmType(saved.farm_type || farmType);
      setCustomPromptContext(saved.custom_prompt_context);
      setStarterPrompt(saved.starter_prompt);
      if (saved.starter_prompt && !query.trim()) {
        setQuery(saved.starter_prompt);
      }
      localStorage.setItem(LOCAL_CONFIG_KEY, JSON.stringify(saved));
      setSetupStatus(
        isSw
          ? `Mipangilio imehifadhiwa: ${saved.location} (${saved.lat}, ${saved.lon}).`
          : `Saved: ${saved.location} (${saved.lat}, ${saved.lon}) • ${saved.farm_type}.`
      );
    } catch {
      localStorage.setItem(LOCAL_CONFIG_KEY, JSON.stringify({ ...payload, configured_on_startup: true }));
      setSetupStatus(
        isSw
          ? "Imehifadhiwa kwenye kivinjari (backend haikujibu)."
          : "Saved locally in browser (backend unreachable to persist on disk)."
      );
    } finally {
      setSavingSetup(false);
    }
  }

  const runRealtimeId = useCallback(
    async (dataUrl: string, filename: string, stats: ImageTelemetry): Promise<RealtimeIdResult | null> => {
      try {
        const res = await fetch("/api/identify-realtime", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            query: "",
            language: language === "auto" ? null : language,
            image_base64: dataUrl,
            image_filename: filename,
            image_stats: stats,
          }),
        });
        if (!res.ok) return null;
        return (await res.json()) as RealtimeIdResult;
      } catch {
        return null;
      }
    },
    [language]
  );

  const stopCameraScan = useCallback(() => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    setCameraActive(false);
    setLiveResult(null);
  }, []);

  async function startCameraScan() {
    setErrorMsg(null);
    if (!navigator.mediaDevices?.getUserMedia) {
      setErrorMsg(
        isSw
          ? "Kivinjari hakiauni kamera ya moja kwa moja. Tumia kitufe cha Picha kupakia picha."
          : "Live camera access is unavailable in this browser. Use the Photo button to upload an image."
      );
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "environment", width: { ideal: 640 }, height: { ideal: 480 } },
        audio: false,
      });
      streamRef.current = stream;
      setCameraActive(true);
    } catch {
      setErrorMsg(
        isSw
          ? "Ruhusa ya kamera imekataliwa. Ruhusu kamera au pakia picha."
          : "Camera permission denied or no camera found. Allow camera access or upload a photo."
      );
    }
  }

  useEffect(() => {
    if (!cameraActive || !streamRef.current) return;
    if (videoRef.current) {
      videoRef.current.srcObject = streamRef.current;
    }
    const timer = window.setInterval(async () => {
      const video = videoRef.current;
      if (!video || video.readyState < 2 || scanInFlightRef.current) return;
      scanInFlightRef.current = true;
      try {
        const canvas = document.createElement("canvas");
        canvas.width = Math.min(video.videoWidth || 384, 512);
        canvas.height = Math.min(video.videoHeight || 384, 512);
        const ctx = canvas.getContext("2d");
        if (!ctx) return;
        ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
        const dataUrl = canvas.toDataURL("image/jpeg", 0.82);
        const stats = await computeImageTelemetry(dataUrl);
        const result = await runRealtimeId(dataUrl, "live_camera.jpg", stats);
        if (result) {
          setLiveResult(result);
        }
      } finally {
        scanInFlightRef.current = false;
      }
    }, 1800);

    return () => {
      window.clearInterval(timer);
    };
  }, [cameraActive, runRealtimeId]);

  useEffect(() => {
    return () => {
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((t) => t.stop());
      }
    };
  }, []);

  async function captureCameraAndAsk() {
    const video = videoRef.current;
    if (!video || video.readyState < 2) return;
    const canvas = document.createElement("canvas");
    canvas.width = Math.min(video.videoWidth || 512, 640);
    canvas.height = Math.min(video.videoHeight || 512, 640);
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    const dataUrl = canvas.toDataURL("image/jpeg", 0.88);
    const stats = await computeImageTelemetry(dataUrl);
    stopCameraScan();
    await askAIWithAttachment(
      query.trim() || (isSw ? "Tambua mmea huu wa kamera na unishauri" : "Identify this scanned plant and advise"),
      dataUrl,
      "live_scan.jpg",
      stats
    );
  }

  function handleImageSelect(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setErrorMsg(null);
    if (!file.type.startsWith("image/")) {
      setErrorMsg(
        isSw ? "Tafadhali chagua faili la picha (JPG, PNG, WEBP)." : "Please select a valid image file (JPG, PNG, or WEBP)."
      );
      e.target.value = "";
      return;
    }
    if (file.size > MAX_IMAGE_BYTES) {
      setErrorMsg(
        isSw ? "Picha ni kubwa sana (>5 MB). Tafadhali punguza ukubwa." : "Image file is larger than 5 MB. Please choose a smaller photo."
      );
      e.target.value = "";
      return;
    }
    const reader = new FileReader();
    reader.onload = async () => {
      const dataUrl = String(reader.result || "");
      const stats = await computeImageTelemetry(dataUrl);
      setPendingImageB64(dataUrl);
      setPendingImageName(file.name);
      setPendingImageStats(stats);
      setRealtimePreview(null);
      const instant = await runRealtimeId(dataUrl, file.name, stats);
      if (instant) {
        setRealtimePreview(instant);
      }
    };
    reader.readAsDataURL(file);
    e.target.value = "";
  }

  function clearPendingImage() {
    setPendingImageB64(null);
    setPendingImageName(null);
    setPendingImageStats(null);
    setRealtimePreview(null);
  }

  async function askAIWithAttachment(
    textQuery: string,
    attachedB64: string | null,
    attachedName: string | null,
    attachedStats: ImageTelemetry | null,
    overridePrevQuery?: string | null
  ) {
    setComposerDocked(true);
    const q = textQuery.trim();
    if (!q && !attachedB64) {
      setErrorMsg(isSw ? "Andika swali au pakia picha kabla ya kutuma." : "Please type a question or upload a photo before sending.");
      return;
    }
    const displayText = q || (isSw ? "Tambua picha hii ya zao" : "Identify this uploaded plant/crop photo");
    const prevQueryToSend = overridePrevQuery !== undefined ? overridePrevQuery : replyContextQuery;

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
    setReplyContextQuery(null);
    clearPendingImage();
    setProgressStage(0);
    setLoading(true);
    setErrorMsg(null);
    const progressTimers = [
      window.setTimeout(() => setProgressStage(1), 700),
      window.setTimeout(() => setProgressStage(2), 1700),
    ];

    try {
      const res = await fetch("/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          query: q,
          language: language === "auto" ? null : language,
          location: location.trim() || null,
          lat,
          lon,
          currency,
          previous_query: prevQueryToSend || null,
          image_base64: attachedB64,
          image_filename: attachedName,
          image_stats: attachedStats,
        }),
      });
      if (!res.ok) {
        const errBody = await res.json().catch(() => null);
        throw new Error(errBody?.detail || `Server returned ${res.status}`);
      }
      const data: OrchestratorResponse = await res.json();
      shouldScrollToResponseRef.current = true;
      setChatHistory((prev) => [
        ...prev,
        {
          id: Date.now() + 1,
          role: "assistant",
          text: data.answer,
          response: data,
        },
      ]);
      if (data.needs_clarification) {
        setReplyContextQuery(q);
      }
      if (data.routing.selected_agent === "inventory_agent") {
        loadStorage();
      }
    } catch (err) {
      setErrorMsg(
        err instanceof Error
          ? err.message
          : isSw
            ? "Hitilafu imetokea wakati wa kutuma swali."
            : "Could not get an answer from the server. Check your connection and try again."
      );
    } finally {
      progressTimers.forEach(window.clearTimeout);
      setLoading(false);
    }
  }

  async function askAI(overrideQuery?: string) {
    await askAIWithAttachment(overrideQuery ?? query, pendingImageB64, pendingImageName, pendingImageStats);
  }

  async function handleAddStock(e: FormEvent) {
    e.preventDefault();
    setStockMsg(null);

    const cropClean = addCrop.trim();
    const qtyNum = Number(addQty);
    const moistureNum = Number(addMoisture);

    if (!cropClean) {
      setStockMsg({ type: "err", text: isSw ? "Tafadhali jaza jina la zao." : "Please enter a crop name." });
      return;
    }
    if (!Number.isFinite(qtyNum) || qtyNum <= 0) {
      setStockMsg({ type: "err", text: isSw ? "Kiasi (kg) lazima kiwe zaidi ya 0." : "Quantity must be greater than 0 kg." });
      return;
    }
    if (!Number.isFinite(moistureNum) || moistureNum < 0 || moistureNum > 100) {
      setStockMsg({ type: "err", text: isSw ? "Unyevu lazima uwe kati ya 0% na 100%." : "Moisture percentage must be between 0% and 100%." });
      return;
    }

    try {
      const res = await fetch("/api/inventory", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          crop: cropClean,
          quantity_kg: qtyNum,
          moisture_pct: moistureNum,
          facility_id: Number(addFacilityId),
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        setStockMsg({ type: "err", text: data.detail || "Failed to add stock." });
      } else {
        setStockMsg({
          type: "ok",
          text: isSw
            ? `Imehifadhiwa kilo ${qtyNum} za ${cropClean} katika ${data.item.facility_name}.`
            : `Stored ${qtyNum} kg of ${cropClean} in ${data.item.facility_name}.`,
        });
        loadStorage();
      }
    } catch {
      setStockMsg({
        type: "err",
        text: isSw ? "Imeshindikana kufikia seva /api/inventory." : "Unable to reach backend /api/inventory.",
      });
    }
  }

  async function handleAddFacility(e: FormEvent) {
    e.preventDefault();
    setStockMsg(null);
    try {
      const res = await fetch("/api/storage/facilities", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: facilityName.trim(),
          location: location.trim(),
          capacity_kg: Number(facilityCapacity),
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Failed to add storage facility.");
      setFacilityName("");
      setAddFacilityId(String(data.facility.id));
      setStockMsg({ type: "ok", text: isSw ? "Ghala limehifadhiwa." : "Storage facility saved." });
      await loadStorage();
    } catch (cause) {
      setStockMsg({
        type: "err",
        text: cause instanceof Error ? cause.message : (isSw ? "Imeshindikana kuhifadhi ghala." : "Unable to save storage facility."),
      });
    }
  }

  return (
    <div className="shamba-shell">
      <a href="#main-content" className="skip-link">
        Skip to chat
      </a>

      <header className={`shamba-header ${activePage === "chat" ? "has-status-panel" : ""} ${sidebarCollapsed ? "sidebar-collapsed" : ""}`}>
        <div className="header-left">
          <button
            type="button"
            className="icon-btn"
            aria-label={
              isDesktopViewport
                ? sidebarCollapsed ? (isSw ? "Panua menyu ya pembeni" : "Expand sidebar") : (isSw ? "Funga menyu ya pembeni" : "Collapse sidebar")
                : sidebarOpen ? (isSw ? "Funga menyu ya pembeni" : "Close sidebar") : (isSw ? "Fungua menyu ya pembeni" : "Open sidebar")
            }
            title={
              isDesktopViewport
                ? sidebarCollapsed ? (isSw ? "Panua menyu ya pembeni" : "Expand sidebar") : (isSw ? "Funga menyu ya pembeni" : "Collapse sidebar")
                : sidebarOpen ? (isSw ? "Funga menyu ya pembeni" : "Close sidebar") : (isSw ? "Fungua menyu ya pembeni" : "Open sidebar")
            }
            aria-expanded={isDesktopViewport ? !sidebarCollapsed : sidebarOpen}
            aria-controls="shamba-left-sidebar"
            onClick={() => {
              if (window.matchMedia("(min-width: 769px)").matches) {
                setSidebarCollapsed((collapsed) => !collapsed);
              } else {
                setSidebarOpen((open) => !open);
              }
            }}
          >
            <SidebarIcon />
          </button>
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <LeafIcon />
            <h1>Shamba Hai</h1>
          </div>
        </div>
        <div className="header-right">
          <button
            type="button"
            className="lang-toggle-btn"
            onClick={() => void toggleLanguage()}
            aria-label={isSw ? "Badili lugha kwenda Kiingereza" : "Switch language to Kiswahili"}
            title={isSw ? "Badili lugha (EN / SW)" : "Toggle language (EN / SW)"}
          >
            <GlobeIcon />
            <span>{language === "sw" ? "SW" : "EN"}</span>
          </button>
          <button
            type="button"
            className="icon-btn"
            onClick={() => setTheme((t) => (t === "dark" ? "light" : "dark"))}
            aria-label={theme === "dark" ? (isSw ? "Washa mwanga" : "Switch to light mode") : isSw ? "Washa giza" : "Switch to dark mode"}
            title={theme === "dark" ? (isSw ? "Light mode" : "Switch to light mode") : isSw ? "Dark mode" : "Switch to dark mode"}
          >
            {theme === "dark" ? <SunIcon /> : <MoonIcon />}
          </button>
        </div>
      </header>

      {backendError && (
        <div
          className="alert-banner"
          role="alert"
          style={{ maxWidth: 948, width: "calc(100% - 32px)", margin: "12px auto 0" }}
        >
          <span>{backendError}</span>
          <button type="button" className="shamba-btn chip" onClick={loadStorage}>
            {isSw ? "Jaribu Tena" : "Retry"}
          </button>
        </div>
      )}

      <div
        className={`sidebar-backdrop ${sidebarOpen ? "open" : ""}`}
        aria-hidden={!sidebarOpen}
        onClick={() => setSidebarOpen(false)}
      />

      <aside
        id="shamba-left-sidebar"
        className={`shamba-sidebar ${sidebarOpen ? "open" : ""} ${sidebarCollapsed ? "collapsed" : ""}`}
        aria-label={isSw ? "Menyu ya pembeni" : "Sidebar"}
      >
        <div className="sidebar-top-bar">
          <strong>{isSw ? "Menyu ya Shamba Hai" : "Shamba Hai Menu"}</strong>
          <button
            type="button"
            className="icon-btn dark"
            aria-label={isSw ? "Funga menyu" : "Close sidebar"}
            onClick={() => setSidebarOpen(false)}
          >
            <CloseIcon />
          </button>
        </div>

        <div className="sidebar-tabs" role="navigation" aria-label={isSw ? "Sehemu za pembeni" : "Sidebar navigation"}>
          <div className="sidebar-brand" aria-label="Shamba Hai">
            <LeafIcon />
          </div>
          <button
            type="button"
            id="tab-history"
            title={isSw ? `Historia (${chatSessions.length})` : `History (${chatSessions.length})`}
            aria-current={activePage === "chat" && sidebarTab === "history" ? "page" : undefined}
            className={`sidebar-tab ${activePage === "chat" && sidebarTab === "history" ? "active" : ""}`}
            onClick={() => {
              setSidebarTab("history");
              setActivePage("chat");
              setSidebarCollapsed(false);
            }}
          >
            <HistoryIcon />
            <span className="sidebar-tab-label">{isSw ? `Historia (${chatSessions.length})` : `History (${chatSessions.length})`}</span>
          </button>
          <button
            type="button"
            id="tab-inventory"
            title={isSw ? "Akiba ya Shamba" : "Farm Inventory"}
            aria-current={activePage === "inventory" ? "page" : undefined}
            className={`sidebar-tab ${activePage === "inventory" ? "active" : ""}`}
            onClick={() => {
              setActivePage("inventory");
              setSidebarOpen(false);
              void loadStorage();
            }}
          >
            <InventoryIcon />
            <span className="sidebar-tab-label">{isSw ? "Akiba ya Shamba" : "Farm Inventory"}</span>
          </button>
          <button
            type="button"
            id="tab-farm-records"
            title={isSw ? "Rekodi za Shamba" : "Farm Records"}
            aria-current={activePage === "farm-records" ? "page" : undefined}
            className={`sidebar-tab ${activePage === "farm-records" ? "active" : ""}`}
            onClick={() => {
              setActivePage("farm-records");
              setSidebarOpen(false);
            }}
          >
            <InventoryIcon />
            <span className="sidebar-tab-label">{isSw ? "Rekodi za Shamba" : "Farm Records"}</span>
          </button>
          <button
            type="button"
            id="tab-settings"
            title={isSw ? "Mipangilio" : "Settings"}
            aria-current={sidebarTab === "settings" ? "page" : undefined}
            className={`sidebar-tab ${sidebarTab === "settings" ? "active" : ""}`}
            onClick={() => {
              setSidebarTab("settings");
              setSidebarCollapsed(false);
            }}
          >
            <SettingsIcon />
            <span className="sidebar-tab-label">{isSw ? "Mipangilio" : "Settings"}</span>
          </button>
        </div>

        <div className="sidebar-panel-body">
        {sidebarTab === "settings" ? (
          <div id="panel-settings" role="tabpanel" aria-labelledby="tab-settings">
            <div className="sidebar-section-title">
              <span>{isSw ? "Mipangilio ya Shamba & AI" : "Farm & AI Settings"}</span>
              <button type="button" className="shamba-btn chip" onClick={useBrowserGps}>
                {isSw ? "Tumia GPS" : "Use GPS"}
              </button>
            </div>

            <form onSubmit={saveStartupSetup}>
              <div className="field-group">
                <label htmlFor="sb-location">{isSw ? "Eneo (Mji / Wilaya / GPS)" : "Location (Town / Sub-County / GPS)"}</label>
                <input
                  id="sb-location"
                  className="shamba-input"
                  value={location}
                  onChange={(e) => setLocation(e.target.value)}
                  placeholder="e.g. Njoro, Molo, Eldoret, Arusha"
                />
                <span className="field-hint">
                  {isSw ? "Hali ya hewa hutumia eneo hili la ndani." : "Used for local weather & soil lookup."}
                </span>
              </div>

              <div className="two-col">
                <div className="field-group">
                  <label htmlFor="sb-lat">{isSw ? "Latitudo" : "Latitude"}</label>
                  <input
                    id="sb-lat"
                    className="shamba-input"
                    type="number"
                    step="0.0001"
                    value={lat}
                    onChange={(e) => setLat(Number(e.target.value))}
                  />
                </div>
                <div className="field-group">
                  <label htmlFor="sb-lon">{isSw ? "Longitudo" : "Longitude"}</label>
                  <input
                    id="sb-lon"
                    className="shamba-input"
                    type="number"
                    step="0.0001"
                    value={lon}
                    onChange={(e) => setLon(Number(e.target.value))}
                  />
                </div>
              </div>

              <div className="two-col">
                <div className="field-group">
                  <label htmlFor="sb-lang">{isSw ? "Lugha" : "Language"}</label>
                  <select
                    id="sb-lang"
                    className="shamba-select"
                    value={language}
                    onChange={(e) => setLanguage(e.target.value as "auto" | "en" | "sw")}
                  >
                    <option value="auto">Auto (EN / SW)</option>
                    <option value="en">English (EN)</option>
                    <option value="sw">Kiswahili (SW)</option>
                  </select>
                </div>

                <div className="field-group">
                  <label htmlFor="sb-currency">{isSw ? "Sarafu" : "Currency"}</label>
                  <select
                    id="sb-currency"
                    className="shamba-select"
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
              </div>

              <div className="field-group">
                <label htmlFor="sb-farm-type">{isSw ? "Aina ya Shamba" : "Farm Type"}</label>
                <select
                  id="sb-farm-type"
                  className="shamba-select"
                  value={farmType}
                  onChange={(e) => setFarmType(e.target.value)}
                >
                  {FARM_TYPE_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {isSw ? opt.sw : opt.en}
                    </option>
                  ))}
                </select>
              </div>

              <div className="field-group">
                <label htmlFor="sb-starter">{isSw ? "Swali la Mwanzo (hiari)" : "Starter Prompt (optional)"}</label>
                <input
                  id="sb-starter"
                  className="shamba-input"
                  value={starterPrompt}
                  onChange={(e) => setStarterPrompt(e.target.value)}
                  placeholder={isSw ? "Mfano: Utabiri wa mvua wiki hii" : "e.g. Check 7-day rain forecast"}
                />
              </div>

              <div className="field-group">
                <label htmlFor="sb-context">{isSw ? "Maelezo ya Shamba (Prompt)" : "Custom Farm Prompt Context"}</label>
                <textarea
                  id="sb-context"
                  className="shamba-textarea"
                  rows={2}
                  value={customPromptContext}
                  onChange={(e) => setCustomPromptContext(e.target.value)}
                  placeholder={
                    isSw
                      ? "Mfano: Ekari 2, udongo mwekundu wa volkano"
                      : "e.g. 2 acres, volcanic loam soil, rain-fed"
                  }
                />
              </div>

              <button type="submit" className="shamba-btn primary" style={{ width: "100%" }} disabled={savingSetup}>
                {savingSetup ? (isSw ? "Inahifadhi..." : "Saving...") : isSw ? "Hifadhi Mipangilio" : "Save Settings"}
              </button>

              {setupStatus && (
                <div className="success-banner" role="status">
                  {setupStatus}
                </div>
              )}
            </form>
          </div>
        ) : (
          <div id="panel-history" role="tabpanel" aria-labelledby="tab-history">
            <div className="sidebar-section-title">
              <span>{isSw ? "Historia ya Mazungumzo" : "Chat History"}</span>
              <button
                type="button"
                className="shamba-btn primary chip"
                onClick={() => {
                  startNewChat();
                  setSidebarOpen(false);
                }}
              >
                {isSw ? "+ Mpya" : "+ New Chat"}
              </button>
            </div>

            {chatSessions.length === 0 ? (
              <p className="muted-meta">
                {isSw
                  ? "Hakuna mazungumzo yaliyohifadhiwa bado. Uliza swali kuanza!"
                  : "No saved conversations yet. Ask a question to start!"}
              </p>
            ) : (
              <div className="history-list" style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                {chatSessions.map((sess) => (
                  <div
                    key={sess.id}
                    className={`facility-card ${sess.id === activeSessionId ? "active-history" : ""}`}
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "center",
                      gap: 8,
                      borderColor: sess.id === activeSessionId ? "#2e7d32" : undefined,
                    }}
                  >
                    <button
                      type="button"
                      onClick={() => loadChatSession(sess)}
                      style={{
                        flex: 1,
                        textAlign: "left",
                        background: "transparent",
                        border: "none",
                        color: "inherit",
                        cursor: "pointer",
                        padding: 0,
                      }}
                    >
                      <div style={{ fontWeight: 600, fontSize: "0.85rem" }}>{sess.title}</div>
                      <div className="muted-meta" style={{ marginTop: 2 }}>
                        {new Date(sess.updatedAt).toLocaleString()} &bull; {sess.turns.length}{" "}
                        {isSw ? "ujumbe" : "msgs"}
                      </div>
                    </button>
                    <button
                      type="button"
                      className="shamba-btn chip"
                      aria-label={isSw ? "Futa mazungumzo" : "Delete chat"}
                      onClick={() => deleteChatSession(sess.id)}
                    >
                      &times;
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
        </div>
      </aside>

      {activePage === "chat" && (
        <aside className="farm-status-panel" aria-label={isSw ? "Muhtasari wa shamba" : "Farm snapshot"}>
          <div className="status-panel-heading">
            <h2>{isSw ? "Muhtasari" : "Farm snapshot"}</h2>
            <span className={`status-pill ${backendError ? "offline" : ""}`}>
              {backendError ? (isSw ? "Nje ya mtandao" : "Offline") : isSw ? "Tayari" : "Ready"}
            </span>
          </div>
          <div className="farm-status-list">
            <div className="farm-status-item">
              <span>{isSw ? "Eneo" : "Location"}</span>
              <strong>{location || (isSw ? "Haijawekwa" : "Not set")}</strong>
            </div>
            <div className="farm-status-item">
              <span>{isSw ? "Aina ya shamba" : "Farm type"}</span>
              <strong>{farmType}</strong>
            </div>
            <div className="farm-status-item">
              <span>{isSw ? "Maghala" : "Storage facilities"}</span>
              <strong>{facilities.length}</strong>
            </div>
            <div className="farm-status-item">
              <span>{isSw ? "Akiba zilizohifadhiwa" : "Stored batches"}</span>
              <strong>{items.length}</strong>
            </div>
            <div className="farm-status-item">
              <span>{isSw ? "Uwezo uliotumika" : "Storage used"}</span>
              <strong>{summary ? `${summary.overall_utilization_pct}%` : "—"}</strong>
            </div>
          </div>
          <p className="status-panel-note">
            {isSw ? "Muhtasari huu hutumia mipangilio na akiba ya sasa ya shamba." : "Live summary from your farm setup and stored crops."}
          </p>
        </aside>
      )}

      <div className={`shamba-workspace ${activePage === "chat" ? "has-status-panel" : ""} ${sidebarCollapsed ? "sidebar-collapsed" : ""}`}>
        {activePage === "farm-records" ? (
          <FarmRecords isSw={isSw} location={location} />
        ) : activePage === "inventory" ? (
          <main id="main-content" className="inventory-page" aria-label={isSw ? "Akiba ya Shamba" : "Farm Inventory"}>
            <div className="inventory-page-header">
              <div>
                <h2 style={{ margin: 0 }}>{isSw ? "Akiba & Maghala ya Shamba" : "Farm Inventory & Storage"}</h2>
                {summary && (
                  <div className="muted-meta" style={{ marginTop: 4 }}>
                    {isSw ? "Matumizi:" : "Used:"}{" "}
                    <strong>
                      {summary.total_used_kg} / {summary.total_capacity_kg} kg ({summary.overall_utilization_pct}%)
                    </strong>{" "}
                    &bull; <strong>KES {summary.estimated_stock_value_kes.toLocaleString()}</strong>
                  </div>
                )}
              </div>
              <div style={{ display: "flex", gap: 8 }}>
                <button type="button" className="shamba-btn chip" onClick={() => void loadStorage()}>
                  {isSw ? "Onyesha Upya" : "Refresh"}
                </button>
                <button
                  type="button"
                  className="shamba-btn primary chip"
                  style={{ display: "inline-flex", alignItems: "center", gap: 6 }}
                  onClick={() => setActivePage("chat")}
                >
                  <ChatIcon />
                  <span>{isSw ? "Rudi Kwenye Mazungumzo" : "Back to AI Chat"}</span>
                </button>
              </div>
            </div>

            <div className="inventory-page-grid">
              {facilities.map((f) => (
                <div key={f.id} className="facility-card">
                  <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.88rem" }}>
                    <strong>{f.name}</strong>
                    <span>
                      {f.used_kg}/{f.capacity_kg} kg ({f.utilization_pct}%)
                    </span>
                  </div>
                  <div
                    className="progress-track"
                    role="progressbar"
                    aria-label={`${f.name} utilization`}
                    aria-valuenow={f.utilization_pct}
                    aria-valuemin={0}
                    aria-valuemax={100}
                  >
                    <div className="progress-fill" style={{ width: `${Math.min(f.utilization_pct, 100)}%` }} />
                  </div>
                  <div className="muted-meta" style={{ marginTop: 4 }}>
                    {f.facility_type} &bull; {f.current_temp_c}°C ({isSw ? "lengo" : "target"} {f.target_temp_c}°C) &bull;{" "}
                    {f.current_humidity_pct}% RH
                  </div>
                </div>
              ))}
            </div>

            {facilities.length === 0 && (
              <section className="facility-card">
                <h3 style={{ fontSize: "1rem", margin: "0 0 10px" }}>
                  {isSw ? "Sajili ghala lako la kwanza" : "Add your first storage facility"}
                </h3>
                <form onSubmit={handleAddFacility}>
                  <div className="two-col">
                    <div className="field-group">
                      <label htmlFor="facility-name">{isSw ? "Jina la ghala" : "Facility name"}</label>
                      <input id="facility-name" className="shamba-input" required value={facilityName} onChange={(e) => setFacilityName(e.target.value)} />
                    </div>
                    <div className="field-group">
                      <label htmlFor="facility-capacity">{isSw ? "Uwezo (kg)" : "Capacity (kg)"}</label>
                      <input id="facility-capacity" className="shamba-input" type="number" min="1" step="any" required value={facilityCapacity} onChange={(e) => setFacilityCapacity(e.target.value)} />
                    </div>
                  </div>
                  <button type="submit" className="shamba-btn primary">{isSw ? "Hifadhi Ghala" : "Save Facility"}</button>
                </form>
              </section>
            )}

            <h3 style={{ fontSize: "1rem", margin: "16px 0 8px" }}>
              {isSw ? "Akiba Iliyopo (FEFO)" : "Stored Crop Batches (FEFO)"}
            </h3>
            <div style={{ overflowX: "auto", marginBottom: 20 }}>
              <table className="inv-table">
                <thead>
                  <tr>
                    <th>{isSw ? "Zao" : "Crop"}</th>
                    <th>{isSw ? "Kiasi" : "Qty"}</th>
                    <th>{isSw ? "Ghala" : "Store"}</th>
                    <th>{isSw ? "Hatari" : "Risk"}</th>
                  </tr>
                </thead>
                <tbody>
                  {items.map((it) => (
                    <tr key={it.id}>
                      <td>
                        <strong>{it.crop}</strong>
                        <div className="muted-meta" style={{ marginTop: 0 }}>
                          {it.days_until_expiry}d
                        </div>
                      </td>
                      <td>{it.quantity_kg} kg</td>
                      <td>{it.facility_name}</td>
                      <td>
                        <span className={`pill pill-${it.risk_level}`}>{it.risk_level}</span>
                      </td>
                    </tr>
                  ))}
                  {items.length === 0 && <tr><td colSpan={4} className="muted-meta">{isSw ? "Hakuna akiba iliyosajiliwa." : "No crop stock recorded yet."}</td></tr>}
                </tbody>
              </table>
            </div>

            <div className="facility-card">
              <h3 style={{ fontSize: "1rem", margin: "0 0 10px" }}>
                {isSw ? "Ongeza Akiba Mpya" : "Add Harvest Batch"}
              </h3>
              <form onSubmit={handleAddStock}>
                <div className="two-col">
                  <div className="field-group">
                    <label htmlFor="add-crop">{isSw ? "Zao" : "Crop"}</label>
                    <input
                      id="add-crop"
                      className="shamba-input"
                      value={addCrop}
                      onChange={(e) => setAddCrop(e.target.value)}
                      placeholder="e.g. maize"
                    />
                  </div>
                  <div className="field-group">
                    <label htmlFor="add-qty">{isSw ? "Kiasi (kg)" : "Quantity (kg)"}</label>
                    <input
                      id="add-qty"
                      className="shamba-input"
                      type="number"
                      min="0.1"
                      step="0.1"
                      value={addQty}
                      onChange={(e) => setAddQty(e.target.value)}
                    />
                  </div>
                  <div className="field-group">
                    <label htmlFor="add-moisture">{isSw ? "Unyevu (%)" : "Moisture (%)"}</label>
                    <input
                      id="add-moisture"
                      className="shamba-input"
                      type="number"
                      min="0"
                      max="100"
                      step="0.1"
                      value={addMoisture}
                      onChange={(e) => setAddMoisture(e.target.value)}
                    />
                  </div>
                  <div className="field-group">
                    <label htmlFor="add-facility">{isSw ? "Ghala" : "Facility"}</label>
                    <select
                      id="add-facility"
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
                </div>
                <button type="submit" className="shamba-btn primary" style={{ width: "100%" }} disabled={facilities.length === 0}>
                  {isSw ? "Hifadhi Mavuno" : "Store Harvest Batch"}
                </button>
              </form>

              {stockMsg && (
                <div
                  className={stockMsg.type === "err" ? "alert-banner" : "success-banner"}
                  role={stockMsg.type === "err" ? "alert" : "status"}
                  style={{ marginTop: 8 }}
                >
                  <span>{stockMsg.text}</span>
                </div>
              )}
            </div>
          </main>
        ) : (
        <main
          id="main-content"
          className={`shamba-main ${composerDocked ? "composer-docked" : "composer-centered"}`}
          aria-label={isSw ? "Mazungumzo ya Shamba Hai" : "Shamba Hai AI Chat"}
        >
          <div className="chat-feed" aria-live="polite" aria-label={isSw ? "Mazungumzo ya AI" : "AI conversation"}>
            {chatHistory.length === 0 && (
              <div className="chat-empty-hero">
                <h2>{isSw ? "Habari! Nikusaidieje shambani leo?" : "How can Shamba Hai help your farm today?"}</h2>
                <p>
                  {isSw
                    ? "Uliza kuhusu mazao, upandaji, hali ya hewa, soko, wadudu, udongo, au pakia picha ya jani."
                    : "Ask about crops, planting, weather, market prices, pests, soil, or upload a plant photo."}
                </p>
              </div>
            )}

            {chatHistory.map((turn) =>
              turn.role === "user" ? (
                <div key={turn.id} className="chat-bubble user">
                  <div>{turn.text}</div>
                  {turn.imagePreview && (
                    <img
                      src={turn.imagePreview}
                      alt={turn.imageName || "Uploaded plant specimen"}
                      className="chat-user-img"
                    />
                  )}
                </div>
              ) : (
                <div
                  key={turn.id}
                  ref={turn.id === latestAssistantTurnId ? latestAssistantRef : undefined}
                  className="chat-bubble assistant"
                >
                  <div className="assistant-badge">Shamba Hai AI</div>

                  {turn.response?.primary_result.alerts?.map((a, idx) => (
                    <div key={idx} className="alert-banner" role="alert">
                      <span>{a}</span>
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

                  {turn.response?.follow_up_questions && turn.response.follow_up_questions.length > 0 && (
                    <div className="recs-box" style={{ marginTop: 8 }}>
                      <strong>
                        {turn.response.needs_clarification
                          ? turn.response.language === "sw"
                            ? "Ili nikusaidie vizuri zaidi, tafadhali fafanua:"
                            : "To give you a better solution, please clarify:"
                          : turn.response.language === "sw"
                            ? "Maswali ya kufuatilia:"
                            : "Follow-up questions:"}
                      </strong>
                      <div style={{ display: "flex", flexWrap: "wrap", gap: 6, marginTop: 6 }}>
                        {turn.response.follow_up_questions.map((fq, idx) => (
                          <button
                            key={idx}
                            type="button"
                            className="shamba-btn chip"
                            onClick={() => {
                              if (turn.response?.needs_clarification) {
                                setReplyContextQuery(turn.response.query);
                                composerRef.current?.focus();
                              } else {
                                void askAIWithAttachment(fq, null, null, null, turn.response?.query || null);
                              }
                            }}
                          >
                            {fq}
                          </button>
                        ))}
                      </div>
                    </div>
                  )}

                  {turn.response && (
                    <details className="routing-details">
                      <summary>
                        {turn.response.language === "sw"
                          ? `Maelezo ya uchambuzi (${turn.response.routing.selected_agent}, ${Math.round(turn.response.routing.confidence * 100)}%)`
                          : `How this was answered (${turn.response.routing.selected_agent}, ${Math.round(turn.response.routing.confidence * 100)}% match)`}
                      </summary>
                      <div className="routing-box">
                        <span className="pill pill-agent">{turn.response.routing.selected_agent}</span>
                        <span className="pill pill-lang">Lang: {turn.response.routing.detected_language.toUpperCase()}</span>
                        {turn.response.routing.secondary_agents.length > 0 && (
                          <span> + {turn.response.routing.secondary_agents.join(", ")}</span>
                        )}
                        <div className="muted-meta" style={{ marginTop: 4 }}>
                          Keywords: <code>{turn.response.routing.matched_keywords.join(", ") || "fallback"}</code>
                          {turn.response.routing.extracted_crop && ` • Crop: ${turn.response.routing.extracted_crop}`}
                          {turn.response.routing.extracted_location && ` • Location: ${turn.response.routing.extracted_location}`}
                        </div>
                        <div className="muted-meta">
                          APIs: {turn.response.primary_result.apis_used.join(" | ")}
                        </div>
                      </div>
                    </details>
                  )}
                </div>
              )
            )}

            {loading && (
              <div className="chat-bubble assistant chat-progress" role="status" aria-live="polite">
                <div className="assistant-badge">Shamba Hai AI</div>
                <div className="progress-log-heading">
                  {isSw ? "Hatua za kuandaa jibu" : "Response progress"}
                </div>
                <ol className="agent-progress-log">
                  {loadingProgressSteps.map((step, index) => {
                    const state = index < progressStage ? "complete" : index === progressStage ? "active" : "pending";
                    return (
                      <li key={step} className={`agent-progress-step ${state}`}>
                        <span className="agent-progress-marker" aria-hidden="true">
                          {state === "complete" ? "✓" : state === "active" ? <span className="agent-progress-spinner" /> : ""}
                        </span>
                        <span>{step}{state === "active" ? <span className="progress-ellipsis">...</span> : ""}</span>
                      </li>
                    );
                  })}
                </ol>
              </div>
            )}
          </div>

          {errorMsg && (
            <div className="alert-banner" role="alert">
              <span>{errorMsg}</span>
            </div>
          )}

          <div className="ask-composer">
            {cameraActive && (
              <div className="live-scanner-box" aria-live="polite">
                <div className="live-scanner-grid">
                  <video ref={videoRef} autoPlay playsInline muted className="live-video" />
                  <div>
                    <div className="live-hud-title">
                      <span>
                        <span className="live-dot" />
                        {isSw ? "Utambuzi wa Moja kwa Moja" : "Real-Time Plant Scanner"}
                      </span>
                      {liveResult && <span className="muted-meta" style={{ marginTop: 0 }}>{liveResult.inference_ms} ms</span>}
                    </div>
                    {liveResult ? (
                      <>
                        <div style={{ fontSize: "0.9rem", marginBottom: 4 }}>
                          <strong>{liveResult.crop_label}</strong> &bull;{" "}
                          <span className={`pill pill-${liveResult.severity}`}>{liveResult.severity}</span>
                          <div>{liveResult.finding}</div>
                        </div>
                        {liveResult.species_predictions.length > 0 && (
                          <div className="muted-meta" style={{ marginTop: 2 }}>
                            {isSw ? "Aina ya mmea:" : "Botanical species:"}{" "}
                            <strong>{liveResult.species_predictions[0].species}</strong> (
                            {Math.round(liveResult.species_predictions[0].confidence * 100)}%)
                          </div>
                        )}
                      </>
                    ) : (
                      <div className="muted-meta">
                        {isSw ? "Elekeza kamera kwenye jani au mmea..." : "Point camera at a plant or leaf..."}
                      </div>
                    )}
                    <div style={{ display: "flex", gap: 8, marginTop: 10, flexWrap: "wrap" }}>
                      <button type="button" className="shamba-btn primary chip" onClick={() => void captureCameraAndAsk()}>
                        {isSw ? "Piga & Uliza AI" : "Capture & Ask AI"}
                      </button>
                      <button type="button" className="shamba-btn chip" onClick={stopCameraScan}>
                        {isSw ? "Zima Kamera" : "Stop Camera"}
                      </button>
                    </div>
                  </div>
                </div>
              </div>
            )}

            {pendingImageB64 && (
              <div className="image-preview-bar">
                <img src={pendingImageB64} alt={pendingImageName || "Pending plant upload"} className="image-preview-thumb" />
                <div style={{ flex: 1 }}>
                  <strong>{pendingImageName}</strong>
                  {realtimePreview && (
                    <div style={{ fontSize: "0.84rem", marginTop: 2 }}>
                      <strong>{realtimePreview.crop_label}</strong> &bull; {realtimePreview.finding}{" "}
                      <span className={`pill pill-${realtimePreview.severity}`}>{realtimePreview.severity}</span>
                      {realtimePreview.species_predictions.length > 0 && (
                        <span> &bull; {realtimePreview.species_predictions[0].species}</span>
                      )}
                      <span className="muted-meta"> ({realtimePreview.inference_ms} ms)</span>
                    </div>
                  )}
                  {pendingImageStats && (
                    <div className="muted-meta" style={{ marginTop: 2 }}>
                      {pendingImageStats.width}x{pendingImageStats.height}px &bull; Green {pendingImageStats.green_pct}% &bull;
                      Yellow {pendingImageStats.yellow_pct}% &bull; Dark/Brown {pendingImageStats.brown_dark_pct}%
                    </div>
                  )}
                </div>
                <button type="button" className="shamba-btn chip" onClick={clearPendingImage}>
                  {isSw ? "Ondoa" : "Remove"}
                </button>
              </div>
            )}

            <form
              onSubmit={(e) => {
                e.preventDefault();
                void askAI();
              }}
            >
              <label htmlFor="farmer-query-input" className="sr-only">
                {isSw ? "Swali la mkulima" : "Farmer question"}
              </label>
              <input
                ref={fileInputRef}
                type="file"
                accept="image/*"
                className="sr-only"
                onChange={handleImageSelect}
              />
              <div className="composer-input-row">
                <div className="image-menu-wrap" ref={imageMenuRef}>
                  <button
                    type="button"
                    className="shamba-btn primary composer-icon-btn"
                    aria-haspopup="menu"
                    aria-expanded={imageMenuOpen}
                    aria-label={isSw ? "Chagua picha au kamera" : "Add image via camera or upload"}
                    title={isSw ? "Picha (Kamera / Pakia)" : "Add Image (Camera / Upload)"}
                    onClick={() => setImageMenuOpen((o) => !o)}
                  >
                    <ImageGalleryIcon />
                  </button>
                  {imageMenuOpen && (
                    <div className="image-menu-popover" role="menu">
                      <button
                        type="button"
                        role="menuitem"
                        className="image-menu-item"
                        onClick={() => {
                          setImageMenuOpen(false);
                          if (cameraActive) {
                            stopCameraScan();
                          } else {
                            void startCameraScan();
                          }
                        }}
                      >
                        <LiveScanIcon />
                        <span>
                          {cameraActive
                            ? isSw
                              ? "Zima Kamera"
                              : "Stop Camera"
                            : isSw
                              ? "Kamera (Skana Hai)"
                              : "Camera"}
                        </span>
                      </button>
                      <button
                        type="button"
                        role="menuitem"
                        className="image-menu-item"
                        onClick={() => {
                          setImageMenuOpen(false);
                          fileInputRef.current?.click();
                        }}
                      >
                        <UploadPhotoIcon />
                        <span>{isSw ? "Pakia Picha" : "Upload"}</span>
                      </button>
                    </div>
                  )}
                </div>

                <textarea
                  ref={composerRef}
                  id="farmer-query-input"
                  rows={3}
                  className="ask-textarea"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  onFocus={() => setComposerDocked(true)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" && !e.shiftKey) {
                      e.preventDefault();
                      void askAI();
                    }
                  }}
                  placeholder={
                    isSw
                      ? "Andika swali lako hapa (Kiswahili au Kiingereza)..."
                      : "Message Shamba Hai in English or Kiswahili..."
                  }
                />

                <button
                  type="submit"
                  className={`shamba-btn primary composer-send-btn ${loading ? "is-loading" : ""}`}
                  aria-label={loading ? (isSw ? "Inatuma" : "Sending") : isSw ? "Tuma" : "Send"}
                  title={loading ? (isSw ? "Inatuma..." : "Sending...") : isSw ? "Tuma" : "Send"}
                  disabled={loading}
                >
                  {loading ? (isSw ? "Inatuma..." : "Sending...") : <SendIcon />}
                </button>
              </div>
              <div className="composer-actions">
                <span className="composer-hint">
                  {isSw ? "Bonyeza Enter kutuma • Shift+Enter mstari mpya" : "Enter to send • Shift+Enter for new line"}
                </span>
              </div>
            </form>
          </div>
        </main>
        )}
      </div>

      <footer className={`dashboard-footer ${sidebarCollapsed ? "sidebar-collapsed" : ""}`}>
        <p>&copy; 2026 Shamba Hai. All rights reserved.</p>
      </footer>
    </div>
  );
}

export default App;
