from pydantic import BaseModel, Field

class AgentResult(BaseModel):
    agent: str
    answer: str
    confidence: float= Field(ge=0, le=1)
    sources: list[str]= []
    needs_expert: bool= False
    

