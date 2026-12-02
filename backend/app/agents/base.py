from __future__ import annotations

from abc import ABC, abstractmethod
from app.models import AgentContext, AgentResult
from app.services.free_apis import FreeAgriAPIs


class BaseAgent(ABC):
    name: str = "base_agent"
    description_en: str = ""
    description_sw: str = ""

    def __init__(self, apis: FreeAgriAPIs) -> None:
        self.apis = apis

    @abstractmethod
    def handle(self, ctx: AgentContext) -> AgentResult:
        """Execute specialized logic and return a bilingual AgentResult."""
        raise NotImplementedError
