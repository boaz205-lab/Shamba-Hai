from __future__ import annotations

import base64
import hashlib
import json
import struct
import urllib.request
from typing import Any, Optional

from app.agents.base import BaseAgent
from app.config import settings
from app.language import crop_display_name, extract_crop
from app.models import AgentContext, AgentResult, ImageTelemetry
from app.services.free_apis import FreeAgriAPIs
from app.services.open_vision import OpenSourcePlantVision


def _decode_image_payload(raw_b64: str) -> tuple[bytes, str]:
    """Decode raw base64 or data URL and return (bytes, mime_type)."""
    mime = "image/jpeg"
    payload = raw_b64.strip()
    if payload.startswith("data:") and "," in payload:
        header, payload = payload.split(",", 1)
        if ";" in header:
            mime = header[5:].split(";", 1)[0] or mime
    data = base64.b64decode(payload, validate=False)
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        mime = "image/png"
    elif data.startswith(b"\xff\xd8\xff"):
        mime = "image/jpeg"
    elif data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        mime = "image/webp"
    elif data.startswith((b"GIF87a", b"GIF89a")):
        mime = "image/gif"
    return data, mime


def _extract_dimensions(data: bytes, mime: str) -> tuple[Optional[int], Optional[int]]:
    try:
        if mime == "image/png" and len(data) >= 24:
            w, h = struct.unpack(">II", data[16:24])
            return int(w), int(h)
        if mime == "image/gif" and len(data) >= 10:
            w, h = struct.unpack("<HH", data[6:10])
            return int(w), int(h)
        if mime == "image/jpeg" and len(data) > 4:
            idx = 2
            while idx + 9 < len(data):
                if data[idx] != 0xFF:
                    break
                marker = data[idx + 1]
                if marker in (0xC0, 0xC1, 0xC2):
                    h, w = struct.unpack(">HH", data[idx + 5 : idx + 9])
                    return int(w), int(h)
                if idx + 4 > len(data):
                    break
                seg_len = struct.unpack(">H", data[idx + 2 : idx + 4])[0]
                if seg_len < 2:
                    break
                idx += 2 + seg_len
    except Exception:
        pass
    return None, None


class ImageIdentificationAgent(BaseAgent):
    name = "image_id_agent"
    description_en = "Open-source ONNX plant & disease recognition, visual RGB telemetry, Vision LLM (if keyed), GBIF, and weather."
    description_sw = "Utambuzi wa mazao na magonjwa kwa modeli ya wazi ya ONNX, vipimo vya rangi, GBIF, na hali ya hewa."

    def __init__(self, apis: FreeAgriAPIs, vision: Optional[OpenSourcePlantVision] = None) -> None:
        super().__init__(apis)
        self.vision = vision or OpenSourcePlantVision()

    def _optional_vision_llm(self, data_url: str, ctx: AgentContext) -> Optional[str]:
        if not settings.llm_api_key or settings.llm_provider != "openai":
            return None
        lang_label = "Swahili (Kiswahili)" if ctx.language == "sw" else "English"
        prompt = (
            f"Analyze this farmer's uploaded agricultural photo in {lang_label}. "
            "Identify: (1) likely crop or plant species, (2) visible pests, diseases, or nutrient stress, "
            "(3) confidence & next scouting/IPM steps. "
            f"Farmer note: '{ctx.query}'. Location: {ctx.location}."
        )
        try:
            body = json.dumps(
                {
                    "model": settings.llm_model,
                    "messages": [
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": prompt},
                                {"type": "image_url", "image_url": {"url": data_url}},
                            ],
                        }
                    ],
                    "temperature": 0.2,
                }
            ).encode("utf-8")
            req = urllib.request.Request(
                f"{settings.llm_base_url.rstrip('/')}/chat/completions",
                data=body,
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {settings.llm_api_key}",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=12) as resp:
                parsed = json.loads(resp.read().decode("utf-8"))
                txt = parsed["choices"][0]["message"]["content"]
                return txt.strip() if txt else None
        except Exception:
            return None

    def _classify_from_telemetry(
        self,
        stats: Optional[ImageTelemetry],
        crop: Optional[str],
        ambient_rh: float,
        lang: str,
    ) -> tuple[str, str, str, list[str]]:
        """Classify visual leaf stress from RGB pixel percentages + humidity."""
        if not stats or stats.green_pct is None:
            if not crop:
                if lang == "sw":
                    return (
                        "Sina uhakika — picha imepokewa lakini zao/mmea haujatambuliwa kwa uhakika",
                        "MEDIUM",
                        "Piga picha ya karibu kwenye mwanga wa mchana (jani au tunda) au taja jina la zao na dalili unazoona.",
                        [],
                    )
                return (
                    "Not sure — image received, but the crop/plant could not be identified with certainty",
                    "MEDIUM",
                    "Capture a closer, well-lit daylight photo of the leaf or mention the crop name and visible symptoms.",
                    [],
                )
            if lang == "sw":
                return (
                    f"Picha ya {crop_display_name(crop, 'sw')} imepokewa (bila vipimo vya rangi au Vision LLM)",
                    "MEDIUM",
                    "Kagua dalili za madoa meusi, majani yanayokunjamana, au njano shambani na upige picha karibu na jani lililoathirika.",
                    [],
                )
            return (
                f"Uploaded {crop_display_name(crop, 'en')} image received (visual triage baseline)",
                "MEDIUM",
                "Capture a close-up of the affected leaf/stem in bright daylight or include symptom keywords (spots, holes, yellowing) for sharper diagnosis.",
                [],
            )

        g = float(stats.green_pct or 0.0)
        y = float(stats.yellow_pct or 0.0)
        b = float(stats.brown_dark_pct or 0.0)
        w = float(stats.white_pale_pct or 0.0)
        alerts: list[str] = []

        if b >= 18.0:
            if ambient_rh >= 72.0:
                alerts.append(
                    f"Mazingira yenye unyevu mwingi ({ambient_rh}%) yanaongeza kasi ya ukungu (Late Blight / Leaf Spot)."
                    if lang == "sw"
                    else f"High ambient humidity ({ambient_rh}%) accelerates fungal spread (Late Blight / Leaf Spot)."
                )
            if lang == "sw":
                return (
                    f"Dalili za madoa meusi/kahawia ({b:.1f}%) — uwezekano wa Ukungu (Blight) au Madoa ya Majani",
                    "HIGH",
                    "Ondoa majani yaliyoathirika, epuka kumwagilia juu ya majani jioni, na nyunyizia dawa ya kinga ya shaba au Mancozeb.",
                    alerts,
                )
            return (
                f"Necrotic brown/dark lesion pattern ({b:.1f}%) — probable Blight / Fungal Leaf Spot",
                "HIGH",
                "Prune heavily spotted lower leaves, switch to morning root-level watering, and apply protective Copper or Mancozeb fungicide.",
                alerts,
            )

        if y >= 22.0:
            if lang == "sw":
                return (
                    f"Majani yanayogeuka njano ({y:.1f}%) — upungufu wa Naitrojeni/Magnesiamu au virusi vya mistari",
                    "MEDIUM",
                    "Hakikisha mifereji ya maji haikwami, weka mbolea ya CAN au mbolea ya majani yenye nitrojeni/magnesiamu, na kagua vidukari.",
                    alerts,
                )
            return (
                f"Significant leaf chlorosis/yellowing ({y:.1f}%) — Nitrogen/Magnesium stress or early viral/root stress",
                "MEDIUM",
                "Check soil drainage, apply CAN or balanced foliar NPK + Mg, and inspect leaf undersides for sap-sucking aphids/whiteflies.",
                alerts,
            )

        if w >= 25.0:
            if lang == "sw":
                return (
                    f"Utando mweupe/poda ({w:.1f}%) — uwezekano wa Powdery Mildew au Nzi Weupe",
                    "MEDIUM",
                    "Boresha mzunguko wa hewa shambani na tumia salfa ya kilimo au mafuta ya mwarobaini chini ya majani.",
                    alerts,
                )
            return (
                f"White/pale surface patches ({w:.1f}%) — possible Powdery Mildew or Whitefly colony",
                "MEDIUM",
                "Improve canopy airflow and spray wettable sulfur or neem extract targeting leaf undersides.",
                alerts,
            )

        if lang == "sw":
            return (
                f"Majani yanaonekana yenye afya nzuri (kijani {g:.1f}%)",
                "LOW",
                "Endelea na ukaguzi wa shamba mara mbili kwa wiki, palizi kwa wakati, na ratiba ya kawaida ya mbolea.",
                alerts,
            )
        return (
            f"Predominantly healthy green foliage ({g:.1f}% green)",
            "LOW",
            "Continue twice-weekly field scouting, timely weeding, and scheduled top-dressing.",
            alerts,
        )

    def handle(self, ctx: AgentContext) -> AgentResult:
        if not ctx.image_base64:
            if ctx.language == "sw":
                return AgentResult(
                    agent_name=self.name,
                    language="sw",
                    answer=(
                        "**Utambuzi wa Picha (Image ID Agent)**\n"
                        "- Hakuna picha iliyopakiwa bado. Tafadhali pakia picha ya jani, shina, tunda, au mdudu ukitumia kitufe cha **Upload Image / Pakia Picha**."
                    ),
                    recommendations=["Piga picha kwenye mwanga wa mchana ikilenga jani au sehemu yenye tatizo."],
                    apis_used=["Image Identification Engine"],
                )
            return AgentResult(
                agent_name=self.name,
                language="en",
                answer=(
                    "**Plant & Pest Image Identification Agent**\n"
                    "- No image was attached to this request. Upload a clear daylight photo of the crop, leaf, or pest using the **Upload Image** control."
                ),
                recommendations=["Capture a sharp close-up in natural daylight against a plain background."],
                apis_used=["Image Identification Engine"],
            )

        try:
            raw_bytes, mime = _decode_image_payload(ctx.image_base64)
        except Exception as exc:
            raise ValueError(f"Invalid uploaded image payload: {exc}") from exc

        width, height = _extract_dimensions(raw_bytes, mime)
        if ctx.image_stats and ctx.image_stats.width and ctx.image_stats.height:
            width = width or ctx.image_stats.width
            height = height or ctx.image_stats.height
        size_kb = round(len(raw_bytes) / 1024.0, 1)
        digest = hashlib.sha256(raw_bytes).hexdigest()[:10]

        onnx_pred = self.vision.classify(raw_bytes)
        inferred_crop: Optional[str] = (
            ctx.crop
            or extract_crop(ctx.image_filename or "")
            or (onnx_pred.get("inferred_crop") if onnx_pred else None)
        )
        crop_label = (
            crop_display_name(inferred_crop, ctx.language)
            if inferred_crop
            else ("Sina uhakika (Haijatambuliwa)" if ctx.language == "sw" else "Not sure (Unidentified)")
        )
        weather = self.apis.get_weather_and_soil_moisture(ctx.lat, ctx.lon)
        ambient_rh = float(weather["current"].get("relative_humidity_2m", 65.0))
        gbif = self.apis.get_gbif_species(inferred_crop) if inferred_crop else {"api": "GBIF (skipped — crop unsure)", "scientific_name": "Unidentified", "family": "N/A"}
        wiki = self.apis.get_wikipedia_summary(inferred_crop.replace("_", " "), lang=ctx.language) if inferred_crop else {"api": "Wikipedia (skipped — crop unsure)", "extract": ""}

        data_url = ctx.image_base64 if ctx.image_base64.startswith("data:") else f"data:{mime};base64,{ctx.image_base64}"
        vision_answer = self._optional_vision_llm(data_url, ctx)

        finding, severity, action_rec, alerts = self._classify_from_telemetry(
            ctx.image_stats, inferred_crop, ambient_rh, ctx.language
        )

        if onnx_pred and onnx_pred.get("top_label"):
            top_lbl = onnx_pred["top_label"]
            top_conf = round(float(onnx_pred["confidence"]) * 100.0, 1)
            disease_crop = self.vision.infer_crop_from_label(top_lbl)
            species_preds = onnx_pred.get("species_predictions") or []
            if onnx_pred.get("low_confidence"):
                severity = "MEDIUM"
                finding = (
                    f"Not sure — low confidence ({top_lbl} {top_conf}%). Please capture a clearer daylight close-up."
                    if ctx.language == "en"
                    else f"Sina uhakika — uhakika ni mdogo ({top_lbl} {top_conf}%). Piga picha ya karibu kwenye mwanga wa mchana."
                )
            elif species_preds and disease_crop and disease_crop != inferred_crop and not onnx_pred.get("is_healthy"):
                sp = species_preds[0]
                sp_conf = round(float(sp["confidence"]) * 100.0, 1)
                finding = (
                    f"PlantNet Species ID: {sp['species']} ({sp_conf}%)"
                    if ctx.language == "en"
                    else f"Utambuzi wa Mimea (PlantNet): {sp['species']} ({sp_conf}%)"
                )
            elif onnx_pred.get("is_healthy"):
                severity = "LOW"
                if species_preds and disease_crop and disease_crop != inferred_crop:
                    sp = species_preds[0]
                    sp_conf = round(float(sp["confidence"]) * 100.0, 1)
                    finding = (
                        f"PlantNet Species ID: {sp['species']} ({sp_conf}%) — Healthy foliage"
                        if ctx.language == "en"
                        else f"Utambuzi wa Mimea (PlantNet): {sp['species']} ({sp_conf}%) — Majani yenye afya"
                    )
                else:
                    finding = (
                        f"ONNX Vision: {top_lbl} ({top_conf}%)"
                        if ctx.language == "en"
                        else f"Utambuzi wa ONNX: {top_lbl} ({top_conf}%)"
                    )
            else:
                severity = "HIGH" if any(k in top_lbl.lower() for k in ("blight", "virus", "rot", "bacterial", "greening")) else "MEDIUM"
                finding = (
                    f"ONNX Vision: {top_lbl} ({top_conf}%)"
                    if ctx.language == "en"
                    else f"Utambuzi wa ONNX: {top_lbl} ({top_conf}%)"
                )
                if ambient_rh >= 72.0 and any(k in top_lbl.lower() for k in ("blight", "mold", "rust", "mildew", "spot")):
                    alerts.append(
                        f"Unyevu wa hewa ({ambient_rh}%) unaongeza kasi ya {top_lbl}."
                        if ctx.language == "sw"
                        else f"Ambient humidity ({ambient_rh}%) increases spread risk for {top_lbl}."
                    )

        dims_str = f"{width}x{height} px" if width and height else "unknown dimensions"
        fname = ctx.image_filename or "uploaded_photo"
        stats_line = ""
        if ctx.image_stats and ctx.image_stats.green_pct is not None:
            s = ctx.image_stats
            stats_line = (
                f"Green {s.green_pct}% | Yellow {s.yellow_pct}% | Brown/Dark {s.brown_dark_pct}% | White/Pale {s.white_pale_pct}%"
            )

        onnx_line = ""
        if onnx_pred and onnx_pred.get("top_predictions"):
            top_list = ", ".join(
                f"{p['label']} ({round(p['confidence'] * 100, 1)}%)" for p in onnx_pred["top_predictions"]
            )
            onnx_line = top_list

        species_line = ""
        if onnx_pred and onnx_pred.get("species_predictions"):
            sp_list = ", ".join(
                f"{p['species']} [{p.get('family', 'Plantae')}] ({round(p['confidence'] * 100, 1)}%)"
                for p in onnx_pred["species_predictions"]
            )
            species_line = sp_list

        apis_used = ["Image Byte/Color Analyzer", weather["api"], gbif["api"], wiki["api"]]
        if onnx_pred:
            apis_used.insert(0, f"Open-Source ONNX ({onnx_pred['model']})")
            if onnx_pred.get("species_model"):
                apis_used.insert(1, f"Open-Source Species ONNX ({onnx_pred['species_model']})")
        if vision_answer:
            apis_used.insert(0, "OpenAI-Compatible Vision LLM")

        if ctx.language == "sw":
            answer = (
                f"**Utambuzi wa Picha ya Zao ({crop_label}) — {ctx.location}**\n"
                f"- **Faili:** `{fname}` ({mime}, {size_kb} KB, {dims_str}, ID `#{digest}`).\n"
                + (
                    f"- **Zao Linalohusishwa (GBIF):** {gbif.get('scientific_name', inferred_crop)} *(Familia: {gbif.get('family', 'N/A')})*.\n"
                    if inferred_crop
                    else "- **Utambuzi wa Zao:** Sina uhakika wa zao kutoka kwenye picha hii.\n"
                )
                + f"- **Matokeo ya Uchambuzi:** {finding} (**Kiwango cha Tahadhari:** {severity}).\n"
            )
            if species_line:
                answer += f"- **Aina ya Mimea (PlantNet 7,806 Species ONNX):** {species_line}.\n"
            if onnx_line:
                answer += f"- **Utabiri wa Magonjwa (ONNX Open-Source):** {onnx_line}.\n"
            if stats_line:
                answer += f"- **Vipimo vya Rangi ya Majani:** {stats_line}.\n"
            if vision_answer:
                answer += f"- **Tathmini ya Vision AI:**\n{vision_answer}\n"
            answer += (
                f"- **Hali ya Hewa ({weather['api']}):** Unyevu {ambient_rh}%.\n"
                f"- **Hatua ya Kuchukua:** {action_rec}"
            )
            recs = [
                action_rec,
                "Kama madoa yanaongezeka ndani ya siku 2-3, pakia picha nyingine ya karibu kwa ufuatiliaji.",
            ]
        else:
            answer = (
                f"**Crop & Plant Image Identification ({crop_label}) — {ctx.location}**\n"
                f"- **Image File:** `{fname}` ({mime}, {size_kb} KB, {dims_str}, ID `#{digest}`).\n"
                + (
                    f"- **Taxonomic Match (GBIF):** {gbif.get('scientific_name', inferred_crop)} *(Family: {gbif.get('family', 'N/A')})*.\n"
                    if inferred_crop
                    else "- **Crop Match:** Not sure — could not confidently identify the crop from this image.\n"
                )
                + f"- **Visual Triage Finding:** {finding} (**Severity:** {severity}).\n"
            )
            if species_line:
                answer += f"- **Botanical Species (PlantNet 7,806 Species ONNX):** {species_line}.\n"
            if onnx_line:
                answer += f"- **Disease Classifier (ONNX Open-Source):** {onnx_line}.\n"
            if stats_line:
                answer += f"- **Foliage Color Telemetry:** {stats_line}.\n"
            if vision_answer:
                answer += f"- **Vision LLM Assessment:**\n{vision_answer}\n"
            answer += (
                f"- **Ambient Disease Context ({weather['api']}):** Relative Humidity {ambient_rh}%.\n"
                f"- **Recommended Action:** {action_rec}"
            )
            recs = [
                action_rec,
                "If lesions spread within 48 hours, upload a close-up underside leaf photo for follow-up.",
            ]

        return AgentResult(
            agent_name=self.name,
            language=ctx.language,
            answer=answer,
            summary_points=[
                f"File: {fname} ({size_kb} KB)",
                f"Severity: {severity}",
                finding,
            ],
            recommendations=recs,
            alerts=alerts,
            apis_used=apis_used,
            data={
                "filename": fname,
                "mime": mime,
                "size_kb": size_kb,
                "width": width,
                "height": height,
                "digest": digest,
                "severity": severity,
                "inferred_crop": inferred_crop,
                "onnx_vision": onnx_pred,
                "vision_llm_used": bool(vision_answer),
                "image_stats": ctx.image_stats.model_dump() if ctx.image_stats else None,
            },
        )

    def identify_realtime(
        self,
        image_base64: str,
        image_filename: Optional[str] = None,
        image_stats: Optional[ImageTelemetry] = None,
        language: str = "en",
    ) -> dict[str, Any]:
        """Low-latency local ONNX plant species + disease identification without external HTTP blocking."""
        raw_bytes, mime = _decode_image_payload(image_base64)
        width, height = _extract_dimensions(raw_bytes, mime)
        onnx_pred = self.vision.classify(raw_bytes)

        inferred_crop: Optional[str] = (
            extract_crop(image_filename or "")
            or (onnx_pred.get("inferred_crop") if onnx_pred else None)
        )
        lang_code = "sw" if language == "sw" else "en"
        crop_label = (
            crop_display_name(inferred_crop, lang_code)
            if inferred_crop
            else ("Sina uhakika (Haijatambuliwa)" if lang_code == "sw" else "Not sure (Unidentified)")
        )
        finding, severity, action_rec, _ = self._classify_from_telemetry(
            image_stats, inferred_crop, 65.0, lang_code
        )
        if onnx_pred and onnx_pred.get("top_label"):
            top_lbl = onnx_pred["top_label"]
            top_conf = round(float(onnx_pred["confidence"]) * 100.0, 1)
            disease_crop = self.vision.infer_crop_from_label(top_lbl)
            species_preds = onnx_pred.get("species_predictions") or []
            if onnx_pred.get("low_confidence"):
                finding = (
                    f"Sina uhakika — picha haijasomeka vizuri ({top_lbl} {top_conf}%)"
                    if lang_code == "sw"
                    else f"Not sure — low confidence ({top_lbl} {top_conf}%). Hold camera closer to leaf."
                )
                severity = "MEDIUM"
            elif species_preds and disease_crop and disease_crop != inferred_crop and not onnx_pred.get("is_healthy"):
                sp = species_preds[0]
                sp_conf = round(float(sp["confidence"]) * 100.0, 1)
                finding = f"{sp['species']} ({sp_conf}%)"
            elif onnx_pred.get("is_healthy"):
                severity = "LOW"
                if species_preds and disease_crop and disease_crop != inferred_crop:
                    sp = species_preds[0]
                    sp_conf = round(float(sp["confidence"]) * 100.0, 1)
                    finding = f"{sp['species']} ({sp_conf}%) — Healthy"
                else:
                    finding = f"{top_lbl} ({top_conf}%)"
            else:
                finding = f"{top_lbl} ({top_conf}%)"
                severity = "HIGH" if any(k in top_lbl.lower() for k in ("blight", "virus", "rot", "bacterial", "greening")) else "MEDIUM"

        return {
            "crop": inferred_crop or "unknown",
            "crop_label": crop_label,
            "finding": finding,
            "severity": severity,
            "recommendation": action_rec,
            "width": width,
            "height": height,
            "inference_ms": onnx_pred.get("inference_ms") if onnx_pred else 0.0,
            "top_predictions": onnx_pred.get("top_predictions", []) if onnx_pred else [],
            "species_predictions": onnx_pred.get("species_predictions", []) if onnx_pred else [],
            "species_model_active": bool(onnx_pred and onnx_pred.get("species_model")),
        }
