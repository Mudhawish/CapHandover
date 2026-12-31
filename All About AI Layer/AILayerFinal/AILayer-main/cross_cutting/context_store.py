"""
Shared Context Store — conversation history, entities, and intermediate results.
Hot layer: Redis. Persistent layer: PostgreSQL.
Ownership rule: only the producing agent writes its own results.
"""


class ContextStore:
    def __init__(self, redis_url: str, postgres_url: str):
        # TODO: initialise Redis client
        # TODO: initialise PostgreSQL connection pool
        raise NotImplementedError

    def get(self, session_id: str, key: str):
        """Retrieve a value from the hot cache (Redis), fall back to PostgreSQL."""
        raise NotImplementedError

    def set(self, session_id: str, key: str, value, owner: str) -> None:
        """Write a value; enforces that only the declared owner can write this key."""
        raise NotImplementedError

    def get_history(self, session_id: str) -> list[dict]:
        """Return full conversation history for the session."""
        raise NotImplementedError
