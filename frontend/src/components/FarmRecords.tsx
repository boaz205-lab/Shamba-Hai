import { type FormEvent, useEffect, useState } from "react";

type FarmRecord = {
  id: number;
  farm_type: "animals" | "crops";
  name: string;
  quantity: number;
  category: string | null;
  purpose: "commercial" | "domestic";
};

type VeterinaryCheckup = {
  id: number;
  farm_record_id: number;
  animal_name: string;
  checkup_date: string;
  vet_comments: string;
  next_checkup_date: string;
};

type Sale = {
  id: number;
  product: string;
  quantity: number;
  unit: string;
  unit_cost: number;
  gross_cost: number;
  sale_date: string;
};

type FarmInventoryItem = {
  id: number;
  item_name: string;
  category: "feed" | "fertilizer";
  quantity: number;
  unit: string;
};

type EnvironmentSnapshot = {
  id: number;
  location: string;
  latitude: number;
  longitude: number;
  soil_type: string | null;
  soil_data: Record<string, unknown>;
  climate_data: Record<string, unknown>;
  sources: string[];
  captured_at: string;
};

interface Props {
  isSw: boolean;
  location: string;
}

const today = new Date().toISOString().slice(0, 10);
const nextMonth = new Date(Date.now() + 30 * 24 * 60 * 60 * 1000).toISOString().slice(0, 10);

async function api<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, init);
  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.detail || `Request failed (${response.status})`);
  }
  return data as T;
}

export default function FarmRecords({ isSw, location }: Props) {
  const [records, setRecords] = useState<FarmRecord[]>([]);
  const [checkups, setCheckups] = useState<VeterinaryCheckup[]>([]);
  const [sales, setSales] = useState<Sale[]>([]);
  const [inventory, setInventory] = useState<FarmInventoryItem[]>([]);
  const [snapshots, setSnapshots] = useState<EnvironmentSnapshot[]>([]);
  const [farmType, setFarmType] = useState<"animals" | "crops">("animals");
  const [name, setName] = useState("");
  const [quantity, setQuantity] = useState("");
  const [category, setCategory] = useState("dairy");
  const [purpose, setPurpose] = useState<"commercial" | "domestic">("commercial");
  const [animalId, setAnimalId] = useState("");
  const [checkupDate, setCheckupDate] = useState(today);
  const [vetComments, setVetComments] = useState("");
  const [nextCheckupDate, setNextCheckupDate] = useState(nextMonth);
  const [soilType, setSoilType] = useState("");
  const [product, setProduct] = useState("");
  const [saleQuantity, setSaleQuantity] = useState("");
  const [saleUnit, setSaleUnit] = useState("kg");
  const [unitCost, setUnitCost] = useState("");
  const [saleDate, setSaleDate] = useState(today);
  const [itemName, setItemName] = useState("");
  const [itemCategory, setItemCategory] = useState<"feed" | "fertilizer">("feed");
  const [itemQuantity, setItemQuantity] = useState("");
  const [itemUnit, setItemUnit] = useState("kg");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function loadRecords() {
    const [recordData, checkupData, saleData, inventoryData, environmentData] = await Promise.all([
      api<{ records: FarmRecord[] }>("/api/farm/records"),
      api<{ checkups: VeterinaryCheckup[] }>("/api/farm/veterinary-checkups"),
      api<{ sales: Sale[] }>("/api/sales"),
      api<{ items: FarmInventoryItem[] }>("/api/farm/inventory"),
      api<{ snapshots: EnvironmentSnapshot[] }>("/api/farm/environment"),
    ]);
    setRecords(recordData.records);
    setCheckups(checkupData.checkups);
    setSales(saleData.sales);
    setInventory(inventoryData.items);
    setSnapshots(environmentData.snapshots);
    setAnimalId((current) => current || String(recordData.records.find((row) => row.farm_type === "animals")?.id || ""));
  }

  useEffect(() => {
    void (async () => {
      try {
        await loadRecords();
      } catch (cause) {
        setError(cause instanceof Error ? cause.message : String(cause));
      }
    })();
  }, []);

  async function submit(action: () => Promise<void>, success: string) {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      await action();
      await loadRecords();
      setMessage(success);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : String(cause));
    } finally {
      setBusy(false);
    }
  }

  function addFarmRecord(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void submit(async () => {
      await api("/api/farm/records", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          farm_type: farmType,
          name,
          quantity: Number(quantity),
          category: farmType === "animals" ? category : null,
          purpose,
        }),
      });
      setName("");
      setQuantity("");
    }, isSw ? "Rekodi ya shamba imehifadhiwa." : "Farm record saved.");
  }

  function addCheckup(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void submit(async () => {
      await api("/api/farm/veterinary-checkups", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          farm_record_id: Number(animalId),
          checkup_date: checkupDate,
          vet_comments: vetComments,
          next_checkup_date: nextCheckupDate,
        }),
      });
      setVetComments("");
    }, isSw ? "Uchunguzi wa daktari wa mifugo umehifadhiwa." : "Veterinary checkup saved.");
  }

  function syncEnvironment() {
    void submit(async () => {
      await api("/api/farm/environment/sync", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ soil_type: soilType || null }),
      });
    }, isSw ? "Taarifa za udongo na hali ya hewa zimehifadhiwa." : "Location-based soil and climate snapshot saved.");
  }

  function addSale(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void submit(async () => {
      await api("/api/sales", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          product,
          quantity: Number(saleQuantity),
          unit: saleUnit,
          unit_cost: Number(unitCost),
          sale_date: saleDate,
        }),
      });
      setProduct("");
      setSaleQuantity("");
      setUnitCost("");
    }, isSw ? "Mauzo yamehifadhiwa." : "Sale saved.");
  }

  function addInventoryItem(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void submit(async () => {
      await api("/api/farm/inventory", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          item_name: itemName,
          category: itemCategory,
          quantity: Number(itemQuantity),
          unit: itemUnit,
        }),
      });
      setItemName("");
      setItemQuantity("");
    }, isSw ? "Bidhaa ya ghala imehifadhiwa." : "Inventory item saved.");
  }

  const animals = records.filter((row) => row.farm_type === "animals");
  const t = (en: string, sw: string) => (isSw ? sw : en);

  return (
    <main id="main-content" className="inventory-page" aria-label={t("Farm records", "Rekodi za shamba")}>
      <div className="inventory-page-header">
        <div>
          <h2 style={{ margin: 0 }}>{t("Farm records", "Rekodi za shamba")}</h2>
          <div className="muted-meta">{t("Structured farm, health, environment, sales and inventory data.", "Taarifa za shamba, afya, mazingira, mauzo na ghala.")}</div>
        </div>
        <button
          type="button"
          className="shamba-btn chip"
          onClick={() => void loadRecords().catch((cause: unknown) => setError(cause instanceof Error ? cause.message : String(cause)))}
          disabled={busy}
        >
          {t("Refresh", "Onyesha upya")}
        </button>
      </div>
      {error && <div className="alert-banner" role="alert">{error}</div>}
      {message && <div className="success-banner" role="status">{message}</div>}

      <section className="facility-card">
        <h3>{t("Animals or crops", "Mifugo au mazao")}</h3>
        <form onSubmit={addFarmRecord}>
          <div className="farm-record-form-grid">
            <div className="field-group">
              <label>{t("Farm type", "Aina ya shamba")}</label>
              <select className="shamba-select" value={farmType} onChange={(event) => setFarmType(event.target.value as "animals" | "crops")}>
                <option value="animals">{t("Animals", "Mifugo")}</option>
                <option value="crops">{t("Crops", "Mazao")}</option>
              </select>
            </div>
            <div className="field-group">
              <label>{farmType === "animals" ? t("Animal kept", "Mnyama anayefugwa") : t("Crop", "Zao")}</label>
              <input className="shamba-input" required value={name} onChange={(event) => setName(event.target.value)} placeholder={farmType === "animals" ? "e.g. Cattle, chicken" : "e.g. Maize"} />
            </div>
            <div className="field-group">
              <label>{t("Quantity", "Idadi")}</label>
              <input className="shamba-input" required type="number" min="0.01" step="any" value={quantity} onChange={(event) => setQuantity(event.target.value)} />
            </div>
            {farmType === "animals" && (
              <div className="field-group">
                <label>{t("Category", "Aina")}</label>
                <select className="shamba-select" value={category} onChange={(event) => setCategory(event.target.value)}>
                  <option value="dairy">Dairy</option>
                  <option value="beef">Beef</option>
                  <option value="broiler">Broiler</option>
                  <option value="layers">Layers</option>
                  <option value="hybrid">Hybrid</option>
                  <option value="kienyeji">Kienyeji</option>
                </select>
              </div>
            )}
            <div className="field-group">
              <label>{t("Purpose", "Matumizi")}</label>
              <select className="shamba-select" value={purpose} onChange={(event) => setPurpose(event.target.value as "commercial" | "domestic")}>
                <option value="commercial">{t("Commercial", "Biashara")}</option>
                <option value="domestic">{t("Domestic", "Matumizi ya nyumbani")}</option>
              </select>
            </div>
          </div>
          <button type="submit" className="shamba-btn primary" disabled={busy}>{t("Save farm record", "Hifadhi rekodi")}</button>
        </form>
        <div className="record-table-wrap">
          <table className="inv-table">
            <thead><tr><th>{t("Type", "Aina")}</th><th>{t("Name", "Jina")}</th><th>{t("Quantity", "Idadi")}</th><th>{t("Category", "Kundi")}</th><th>{t("Purpose", "Matumizi")}</th></tr></thead>
            <tbody>{records.map((row) => <tr key={row.id}><td>{row.farm_type}</td><td>{row.name}</td><td>{row.quantity}</td><td>{row.category || "—"}</td><td>{row.purpose}</td></tr>)}</tbody>
          </table>
          {records.length === 0 && <p className="muted-meta">{t("No farm records yet.", "Bado hakuna rekodi za shamba.")}</p>}
        </div>
      </section>

      <section className="facility-card">
        <h3>{t("Veterinary checkups", "Uchunguzi wa mifugo")}</h3>
        <form onSubmit={addCheckup}>
          <div className="farm-record-form-grid">
            <div className="field-group">
              <label>{t("Animal", "Mnyama")}</label>
              <select className="shamba-select" required value={animalId} onChange={(event) => setAnimalId(event.target.value)}>
                <option value="">{t("Select animal record", "Chagua rekodi ya mnyama")}</option>
                {animals.map((row) => <option key={row.id} value={row.id}>{row.name} ({row.quantity})</option>)}
              </select>
            </div>
            <div className="field-group"><label>{t("Last checkup", "Uchunguzi wa mwisho")}</label><input className="shamba-input" type="date" required value={checkupDate} onChange={(event) => setCheckupDate(event.target.value)} /></div>
            <div className="field-group"><label>{t("Next checkup", "Uchunguzi unaofuata")}</label><input className="shamba-input" type="date" required value={nextCheckupDate} onChange={(event) => setNextCheckupDate(event.target.value)} /></div>
          </div>
          <div className="field-group"><label>{t("Veterinarian's comments", "Maoni ya daktari wa mifugo")}</label><textarea className="shamba-textarea" required rows={2} value={vetComments} onChange={(event) => setVetComments(event.target.value)} /></div>
          <button type="submit" className="shamba-btn primary" disabled={busy || animals.length === 0}>{t("Save checkup", "Hifadhi uchunguzi")}</button>
        </form>
        <div className="record-table-wrap">
          <table className="inv-table"><thead><tr><th>{t("Animal", "Mnyama")}</th><th>{t("Last checkup", "Uchunguzi wa mwisho")}</th><th>{t("Vet comments", "Maoni ya daktari")}</th><th>{t("Next checkup", "Ufuatao")}</th></tr></thead>
            <tbody>{checkups.map((row) => <tr key={row.id}><td>{row.animal_name}</td><td>{row.checkup_date}</td><td>{row.vet_comments}</td><td>{row.next_checkup_date}</td></tr>)}</tbody>
          </table>
        </div>
      </section>

      <section className="facility-card">
        <h3>{t("Soil and climate history", "Historia ya udongo na hali ya hewa")}</h3>
        <p className="muted-meta">{t(`Location data will use ${location || "the saved farm location"} coordinates. Each sync adds a dated snapshot.`, `Taarifa zitatumia viwianishi vya ${location || "eneo lililohifadhiwa"}. Kila usawazishaji huongeza rekodi yenye tarehe.`)}</p>
        <div className="farm-record-form-grid">
          <div className="field-group"><label>{t("Known soil type (optional)", "Aina ya udongo (hiari)")}</label><input className="shamba-input" value={soilType} onChange={(event) => setSoilType(event.target.value)} placeholder="e.g. Loam" /></div>
          <div className="field-group" style={{ alignSelf: "end" }}><button type="button" className="shamba-btn primary" disabled={busy} onClick={syncEnvironment}>{t("Fetch and save current conditions", "Pata na uhifadhi hali ya sasa")}</button></div>
        </div>
        <div className="record-table-wrap">
          <table className="inv-table"><thead><tr><th>{t("Captured", "Tarehe")}</th><th>{t("Location", "Eneo")}</th><th>{t("Soil type / properties", "Udongo")}</th><th>{t("Climate", "Hali ya hewa")}</th><th>{t("Data sources", "Vyanzo")}</th></tr></thead>
            <tbody>{snapshots.map((row) => <tr key={row.id}><td>{new Date(row.captured_at).toLocaleString()}</td><td>{row.location} ({row.latitude}, {row.longitude})</td><td>{row.soil_type || JSON.stringify(row.soil_data) || "—"}</td><td>{JSON.stringify(row.climate_data) || "—"}</td><td>{row.sources.join(", ") || "—"}</td></tr>)}</tbody>
          </table>
          {snapshots.length === 0 && <p className="muted-meta">{t("No environment snapshots yet.", "Bado hakuna rekodi za mazingira.")}</p>}
        </div>
      </section>

      <div className="farm-records-two-col">
        <section className="facility-card">
          <h3>{t("Sales", "Mauzo")}</h3>
          <form onSubmit={addSale}>
            <div className="farm-record-form-grid">
              <div className="field-group"><label>{t("Product", "Bidhaa")}</label><input className="shamba-input" required value={product} onChange={(event) => setProduct(event.target.value)} /></div>
              <div className="field-group"><label>{t("Quantity", "Kiasi")}</label><input className="shamba-input" required type="number" min="0.01" step="any" value={saleQuantity} onChange={(event) => setSaleQuantity(event.target.value)} /></div>
              <div className="field-group"><label>{t("Unit", "Kipimo")}</label><input className="shamba-input" required value={saleUnit} onChange={(event) => setSaleUnit(event.target.value)} /></div>
              <div className="field-group"><label>{t("Unit cost", "Bei ya kipimo")}</label><input className="shamba-input" required type="number" min="0" step="any" value={unitCost} onChange={(event) => setUnitCost(event.target.value)} /></div>
              <div className="field-group"><label>{t("Sale date", "Tarehe ya mauzo")}</label><input className="shamba-input" required type="date" value={saleDate} onChange={(event) => setSaleDate(event.target.value)} /></div>
            </div>
            <button type="submit" className="shamba-btn primary" disabled={busy}>{t("Save sale", "Hifadhi mauzo")}</button>
          </form>
          <div className="record-table-wrap"><table className="inv-table"><thead><tr><th>{t("Product", "Bidhaa")}</th><th>{t("Qty", "Kiasi")}</th><th>{t("Unit cost", "Bei")}</th><th>{t("Gross cost", "Jumla")}</th></tr></thead><tbody>{sales.map((row) => <tr key={row.id}><td>{row.product}</td><td>{row.quantity} {row.unit}</td><td>{row.unit_cost}</td><td>{row.gross_cost}</td></tr>)}</tbody></table></div>
        </section>

        <section className="facility-card">
          <h3>{t("Feed and fertilizer inventory", "Ghala la chakula na mbolea")}</h3>
          <form onSubmit={addInventoryItem}>
            <div className="farm-record-form-grid">
              <div className="field-group"><label>{t("Inventory type", "Aina ya bidhaa")}</label><select className="shamba-select" value={itemCategory} onChange={(event) => setItemCategory(event.target.value as "feed" | "fertilizer")}><option value="feed">{t("Feed", "Chakula cha mifugo")}</option><option value="fertilizer">{t("Fertilizer", "Mbolea")}</option></select></div>
              <div className="field-group"><label>{t("Item", "Bidhaa")}</label><input className="shamba-input" required value={itemName} onChange={(event) => setItemName(event.target.value)} /></div>
              <div className="field-group"><label>{t("Quantity", "Kiasi")}</label><input className="shamba-input" required type="number" min="0.01" step="any" value={itemQuantity} onChange={(event) => setItemQuantity(event.target.value)} /></div>
              <div className="field-group"><label>{t("Unit", "Kipimo")}</label><input className="shamba-input" required value={itemUnit} onChange={(event) => setItemUnit(event.target.value)} /></div>
            </div>
            <button type="submit" className="shamba-btn primary" disabled={busy}>{t("Save inventory", "Hifadhi bidhaa")}</button>
          </form>
          <div className="record-table-wrap"><table className="inv-table"><thead><tr><th>{t("Type", "Aina")}</th><th>{t("Item", "Bidhaa")}</th><th>{t("Quantity", "Kiasi")}</th></tr></thead><tbody>{inventory.map((row) => <tr key={row.id}><td>{row.category}</td><td>{row.item_name}</td><td>{row.quantity} {row.unit}</td></tr>)}</tbody></table></div>
        </section>
      </div>
    </main>
  );
}
