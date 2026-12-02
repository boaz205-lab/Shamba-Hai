from __future__ import annotations

import urllib.parse
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from app.config import settings
from app.services.http_client import ResilientHttpClient

FALLBACK_COORDS: dict[str, tuple[float, float, str]] = {
    "nakuru": (-0.3031, 36.0800, "Nakuru, Kenya"),
    "nairobi": (-1.2864, 36.8172, "Nairobi, Kenya"),
    "eldoret": (0.5143, 35.2698, "Eldoret, Kenya"),
    "kisumu": (-0.0917, 34.7680, "Kisumu, Kenya"),
    "mombasa": (-4.0435, 39.6682, "Mombasa, Kenya"),
    "nyeri": (-0.4197, 36.9553, "Nyeri, Kenya"),
    "meru": (0.0463, 37.6559, "Meru, Kenya"),
    "kitale": (1.0157, 35.0062, "Kitale, Kenya"),
    "arusha": (-3.3869, 36.6830, "Arusha, Tanzania"),
    "morogoro": (-6.8278, 37.6591, "Morogoro, Tanzania"),
    "dodoma": (-6.1630, 35.7516, "Dodoma, Tanzania"),
    "mbeya": (-8.9094, 33.4608, "Mbeya, Tanzania"),
    "mwanza": (-2.5164, 32.9175, "Mwanza, Tanzania"),
    "kampala": (0.3476, 32.5825, "Kampala, Uganda"),
    "kigali": (-1.9441, 30.0619, "Kigali, Rwanda"),
}


class FreeAgriAPIs:
    """Collection of zero-API-key public APIs for agriculture, weather, soil, taxonomy, and markets."""

    def __init__(self, http_client: Optional[ResilientHttpClient] = None) -> None:
        self.http = http_client or ResilientHttpClient(timeout_seconds=settings.http_timeout_seconds)

    def geocode_location(self, location_name: str) -> dict[str, Any]:
        key = location_name.strip().lower().split(",")[0].strip()
        data = self.http.get_json(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": location_name, "count": 1, "language": "en", "format": "json"},
        )
        if data and data.get("results"):
            top = data["results"][0]
            label = ", ".join(p for p in [top.get("name"), top.get("country")] if p)
            return {
                "lat": float(top["latitude"]),
                "lon": float(top["longitude"]),
                "label": label or location_name,
                "live": True,
                "api": "Open-Meteo Geocoding API",
            }
        if key in FALLBACK_COORDS:
            lat, lon, label = FALLBACK_COORDS[key]
            return {"lat": lat, "lon": lon, "label": label, "live": False, "api": "Local East Africa Gazetteer"}
        return {
            "lat": settings.default_lat,
            "lon": settings.default_lon,
            "label": settings.default_location,
            "live": False,
            "api": "Default Farm Coordinates",
        }

    def get_weather_and_soil_moisture(self, lat: float, lon: float) -> dict[str, Any]:
        data = self.http.get_json(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": lat,
                "longitude": lon,
                "current": "temperature_2m,relative_humidity_2m,precipitation,rain,wind_speed_10m",
                "hourly": "soil_temperature_0cm,soil_moisture_0_to_1cm,soil_moisture_3_to_9cm",
                "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum,precipitation_probability_max,et0_fao_evapotranspiration",
                "forecast_days": 7,
                "timezone": "auto",
            },
        )
        if data and "current" in data and "daily" in data:
            hourly = data.get("hourly", {})
            sm0 = next((v for v in (hourly.get("soil_moisture_0_to_1cm") or []) if v is not None), None)
            sm3 = next((v for v in (hourly.get("soil_moisture_3_to_9cm") or []) if v is not None), None)
            st0 = next((v for v in (hourly.get("soil_temperature_0cm") or []) if v is not None), None)
            return {
                "live": True,
                "api": "Open-Meteo Weather & Soil Forecast API",
                "current": data["current"],
                "daily": data["daily"],
                "soil_surface": {
                    "soil_temperature_0cm_c": st0,
                    "soil_moisture_0_to_1cm_m3m3": sm0,
                    "soil_moisture_3_to_9cm_m3m3": sm3,
                },
            }
        return {
            "live": False,
            "api": "Open-Meteo Weather Fallback",
            "current": {
                "temperature_2m": 22.5,
                "relative_humidity_2m": 64,
                "precipitation": 0.0,
                "wind_speed_10m": 11.0,
            },
            "daily": {
                "time": [(datetime.now(timezone.utc) + timedelta(days=i)).strftime("%Y-%m-%d") for i in range(7)],
                "temperature_2m_max": [25.0, 24.5, 23.8, 24.0, 25.2, 26.0, 25.4],
                "temperature_2m_min": [13.0, 12.8, 13.5, 13.2, 12.9, 13.1, 13.4],
                "precipitation_sum": [1.2, 4.5, 8.0, 2.0, 0.5, 0.0, 3.2],
                "precipitation_probability_max": [30, 55, 70, 40, 20, 15, 45],
                "et0_fao_evapotranspiration": [4.1, 3.8, 3.5, 4.0, 4.3, 4.5, 4.1],
            },
            "soil_surface": {
                "soil_temperature_0cm_c": 21.0,
                "soil_moisture_0_to_1cm_m3m3": 0.24,
                "soil_moisture_3_to_9cm_m3m3": 0.27,
            },
        }

    def get_nasa_power_agro(self, lat: float, lon: float) -> dict[str, Any]:
        end_dt = datetime.now(timezone.utc) - timedelta(days=3)
        start_dt = end_dt - timedelta(days=6)
        data = self.http.get_json(
            "https://power.larc.nasa.gov/api/temporal/daily/point",
            params={
                "parameters": "T2M,PRECTOTCORR,RH2M,ALLSKY_SFC_SW_DWN",
                "community": "AG",
                "longitude": round(lon, 4),
                "latitude": round(lat, 4),
                "start": start_dt.strftime("%Y%m%d"),
                "end": end_dt.strftime("%Y%m%d"),
                "format": "JSON",
            },
            timeout=6.0,
        )
        if data and "properties" in data and "parameter" in data["properties"]:
            params = data["properties"]["parameter"]

            def _avg(series: dict[str, float]) -> Optional[float]:
                vals = [v for v in series.values() if v is not None and v > -900]
                return round(sum(vals) / len(vals), 2) if vals else None

            rain_vals = [v for v in (params.get("PRECTOTCORR") or {}).values() if v is not None and v > -900]
            return {
                "live": True,
                "api": "NASA POWER Agroclimatology API",
                "avg_temp_c": _avg(params.get("T2M", {})),
                "avg_rh_pct": _avg(params.get("RH2M", {})),
                "avg_solar_kwh_m2_day": _avg(params.get("ALLSKY_SFC_SW_DWN", {})),
                "recent_7d_rain_mm": round(sum(rain_vals), 2) if rain_vals else None,
            }
        return {
            "live": False,
            "api": "NASA POWER Agroclimatology Fallback",
            "avg_temp_c": 20.8,
            "avg_rh_pct": 66.0,
            "avg_solar_kwh_m2_day": 5.4,
            "recent_7d_rain_mm": 18.5,
        }

    def get_soilgrids_properties(self, lat: float, lon: float) -> dict[str, Any]:
        data = self.http.get_json(
            "https://rest.isric.org/soilgrids/v2.0/properties/query",
            params={
                "lon": round(lon, 4),
                "lat": round(lat, 4),
                "property": ["phh2o", "soc", "clay", "sand", "nitrogen"],
                "depth": "0-5cm",
                "value": "mean",
            },
            timeout=5.5,
        )
        if data and "properties" in data and "layers" in data["properties"]:
            parsed: dict[str, Optional[float]] = {}
            for layer in data["properties"]["layers"]:
                name = layer.get("name")
                depths = layer.get("depths") or []
                if depths:
                    val = (depths[0].get("values") or {}).get("mean")
                    if val is not None:
                        if name == "phh2o":
                            parsed["ph"] = round(val / 10.0, 2)
                        elif name == "soc":
                            parsed["organic_carbon_pct"] = round(val / 100.0, 2)
                        elif name in ("clay", "sand"):
                            parsed[f"{name}_pct"] = round(val / 10.0, 1)
                        elif name == "nitrogen":
                            parsed["nitrogen_g_kg"] = round(val / 100.0, 2)
            if parsed:
                return {"live": True, "api": "ISRIC SoilGrids v2.0 REST API", **parsed}

        return {
            "live": False,
            "api": "ISRIC SoilGrids Regional Baseline",
            "ph": 6.1,
            "organic_carbon_pct": 2.1,
            "clay_pct": 31.0,
            "sand_pct": 42.0,
            "nitrogen_g_kg": 1.8,
        }

    def get_gbif_species(self, scientific_or_common_name: str) -> dict[str, Any]:
        data = self.http.get_json(
            "https://api.gbif.org/v1/species/match",
            params={"name": scientific_or_common_name},
        )
        if data and data.get("usageKey") and data.get("matchType") != "NONE":
            return {
                "live": True,
                "api": "GBIF Species Taxonomy API",
                "scientific_name": data.get("scientificName") or data.get("canonicalName"),
                "canonical_name": data.get("canonicalName"),
                "kingdom": data.get("kingdom"),
                "family": data.get("family"),
                "rank": data.get("rank"),
                "usage_key": data.get("usageKey"),
            }
        search = self.http.get_json(
            "https://api.gbif.org/v1/species/search",
            params={"q": scientific_or_common_name, "limit": 1},
        )
        if search and search.get("results"):
            top = search["results"][0]
            return {
                "live": True,
                "api": "GBIF Species Taxonomy API",
                "scientific_name": top.get("scientificName") or top.get("canonicalName"),
                "canonical_name": top.get("canonicalName"),
                "kingdom": top.get("kingdom"),
                "family": top.get("family"),
                "rank": top.get("rank"),
                "usage_key": top.get("key"),
            }
        return {"live": False, "api": "GBIF Taxonomy Fallback", "scientific_name": scientific_or_common_name}

    def get_wikipedia_summary(self, title: str, lang: str = "en") -> dict[str, Any]:
        encoded = urllib.parse.quote(title.replace(" ", "_"))
        data = self.http.get_json(f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/{encoded}")
        if not data and lang != "en":
            data = self.http.get_json(f"https://en.wikipedia.org/api/rest_v1/page/summary/{encoded}")
            lang = "en"
        if data and data.get("extract"):
            return {
                "live": True,
                "api": f"Wikipedia REST API ({lang})",
                "title": data.get("title", title),
                "extract": data.get("extract", ""),
                "url": (data.get("content_urls") or {}).get("desktop", {}).get("page", ""),
            }
        return {"live": False, "api": "Local Knowledge Base", "title": title, "extract": "", "url": ""}

    def get_exchange_rates(self) -> dict[str, Any]:
        data = self.http.get_json("https://open.er-api.com/v6/latest/USD")
        if data and data.get("result") == "success" and isinstance(data.get("rates"), dict):
            rates = data["rates"]
            return {
                "live": True,
                "api": "Open Exchange Rates API (open.er-api.com)",
                "base": "USD",
                "updated_utc": data.get("time_last_update_utc", ""),
                "rates": {
                    "USD": 1.0,
                    "KES": float(rates.get("KES", 129.0)),
                    "TZS": float(rates.get("TZS", 2650.0)),
                    "UGX": float(rates.get("UGX", 3700.0)),
                    "RWF": float(rates.get("RWF", 1360.0)),
                },
            }
        return {
            "live": False,
            "api": "East Africa FX Baseline",
            "base": "USD",
            "updated_utc": "cached",
            "rates": {"USD": 1.0, "KES": 129.0, "TZS": 2650.0, "UGX": 3700.0, "RWF": 1360.0},
        }

    def get_world_bank_crop_index(self, country_code: str = "KEN") -> dict[str, Any]:
        data = self.http.get_json(
            f"https://api.worldbank.org/v2/country/{country_code}/indicator/AG.PRD.CROP.XD",
            params={"format": "json", "per_page": 5},
        )
        items = data.get("items") if data else None
        if isinstance(items, list) and len(items) >= 2 and isinstance(items[1], list):
            for entry in items[1]:
                if entry.get("value") is not None:
                    return {
                        "live": True,
                        "api": "World Bank Open Data API (AG.PRD.CROP.XD)",
                        "country": (entry.get("country") or {}).get("value", country_code),
                        "year": entry.get("date"),
                        "crop_production_index": round(float(entry["value"]), 2),
                    }
        return {
            "live": False,
            "api": "World Bank Baseline",
            "country": country_code,
            "year": "2023",
            "crop_production_index": 116.4,
        }
