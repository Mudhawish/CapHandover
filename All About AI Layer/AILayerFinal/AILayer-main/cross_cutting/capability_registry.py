"""
Capability Registry — dynamic agent registration and semantic capability matching.
Agents register their capabilities at startup; the registry resolves the best
agent for a given task via embedding-based semantic matching.
"""


class CapabilityRegistry:
    def __init__(self):
        self._registry: dict[str, dict] = {}

    def register(self, agent_id: str, manifest: dict) -> None:
        """Register an agent with its capability manifest."""
        # TODO: store manifest and embed capability descriptions
        raise NotImplementedError

    def resolve(self, task_description: str) -> str:
        """Return the best-matching agent_id for a given task description."""
        # TODO: embed task_description and find closest capability via cosine similarity
        raise NotImplementedError
