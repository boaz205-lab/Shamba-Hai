from agents.weather import agent as weather

REGISTRY = {
    "weather": weather.run,
}