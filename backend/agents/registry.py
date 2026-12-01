from agents.weather import service as weather
from schema import AgentResult

REGISTRY = {
    "weather": weather.run,
}