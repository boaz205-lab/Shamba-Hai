import httpx

WEATHER_API_URL = "https://api.open-meteo.com/v1/forecast"


async def get_weather(latitude, longitude):

    params = {
        "latitude": latitude,
        "longitude": longitude,
        "current": [
            "temperature_2m",
            "relative_humidity_2m",
            "precipitation",
            "wind_speed_10m",
            "weather_code"
        ],
        "daily": [
            "temperature_2m_max",
            "temperature_2m_min",
            "precipitation_sum"
        ],
        "timezone": "Africa/Nairobi",
        "forecast_days": 7
    }

    async with httpx.AsyncClient() as client:

        response = await client.get(
            WEATHER_API_URL,
            params=params
        )

        response.raise_for_status()

        return response.json()