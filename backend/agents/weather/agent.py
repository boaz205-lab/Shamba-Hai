from collections.abc import Mapping
from math import isfinite
from typing import Any

from agents.weather.service import WEATHER_API_URL, get_weather
from schema import AgentResult


def _coordinate(value: Any, minimum: float, maximum: float) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        coordinate = float(value)
    except (TypeError, ValueError):
        return None
    if not isfinite(coordinate) or not minimum <= coordinate <= maximum:
        return None
    return coordinate


def _format_number(value: Any) -> str | None:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return f"{value:g}"
    return None


def _at(values: Any, index: int) -> Any:
    if isinstance(values, list) and index < len(values):
        return values[index]
    return None


async def run(state: Mapping[str, Any]) -> AgentResult:
    farm = state.get("farm")
    if not isinstance(farm, Mapping):
        farm = {}

    latitude = _coordinate(farm.get("latitude"), -90, 90)
    longitude = _coordinate(farm.get("longitude"), -180, 180)
    if latitude is None or longitude is None:
        location = farm.get("location")
        where = f" for {location}" if location else ""
        return AgentResult(
            agent="weather",
            answer=f"Please provide latitude and longitude{where} to get a local forecast.",
            confidence=1.0,
        )

    weather = await get_weather(latitude, longitude)
    current = weather.get("current", {})
    daily = weather.get("daily", {})
    if not isinstance(current, Mapping):
        current = {}
    if not isinstance(daily, Mapping):
        daily = {}

    details = []
    current_fields = (
        ("temperature_2m", "temperature", "°C"),
        ("relative_humidity_2m", "humidity", "%"),
        ("precipitation", "precipitation", " mm"),
        ("wind_speed_10m", "wind speed", " km/h"),
    )
    for key, label, unit in current_fields:
        value = _format_number(current.get(key))
        if value is not None:
            details.append(f"{label}: {value}{unit}")

    forecast_days = []
    dates = daily.get("time", [])
    if not isinstance(dates, list):
        dates = []
    for index, date in enumerate(dates):
        high = _format_number(_at(daily.get("temperature_2m_max"), index))
        low = _format_number(_at(daily.get("temperature_2m_min"), index))
        rain = _format_number(_at(daily.get("precipitation_sum"), index))
        values = []
        if high is not None:
            values.append(f"high {high}°C")
        if low is not None:
            values.append(f"low {low}°C")
        if rain is not None:
            values.append(f"rain {rain} mm")
        if values:
            forecast_days.append(f"{date}: {', '.join(values)}")

    summary = []
    if details:
        summary.append("Current conditions: " + ", ".join(details) + ".")
    if forecast_days:
        summary.append("Forecast: " + "; ".join(forecast_days) + ".")
    if not summary:
        raise ValueError("Weather provider returned no usable forecast data")

    return AgentResult(
        agent="weather",
        answer=" ".join(summary),
        confidence=0.9,
        sources=[WEATHER_API_URL],
    )
