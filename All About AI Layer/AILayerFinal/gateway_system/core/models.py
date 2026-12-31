from dataclasses import dataclass
from typing import Dict, List, Any

@dataclass
class AgentMessage:
    agent: str
    intent: str
    entities: Dict[str, Any]
    context: List[str]
    metadata: Dict[str, Any]