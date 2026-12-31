# Set required env vars before any module-level imports trigger config/settings.py
import os

os.environ.setdefault("OPENAI_API_KEY", "test-key")
os.environ.setdefault("POSTGRES_URL", "postgresql://test:test@localhost/test")
