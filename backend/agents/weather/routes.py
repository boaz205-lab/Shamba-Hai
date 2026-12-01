
from fastapi import APIRouter, HTTPException, Query
import httpx

from modules.weather.service import get_weather

# Create weather router
router = APIRouter(
    prefix="/api/weather",
    tags=["Weather Module"]
)


# Get current weather and forecast
@router.get("/")
async def get_weather_data(
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180)
):

    try:
        weather_data = await get_weather(
            latitude,
            longitude
        )

        return {
            "success": True,
            "message": "Weather data retrieved successfully",
            "location": {
                "latitude": latitude,
                "longitude": longitude
            },
            "data": weather_data
        }

    except httpx.HTTPError:
        raise HTTPException(
            status_code=503,
            detail="Unable to retrieve weather information"
        )
