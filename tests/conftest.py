import os

os.environ.setdefault("APP_SECRET_KEY", "test-only-session-secret-at-least-32-characters")
os.environ.setdefault("DATABASE_URL", "sqlite:///./test_scheduler.db")
os.environ.setdefault("TOKEN_ENCRYPTION_KEY", "MDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDA=")
os.environ.setdefault("SCHEDULER_ENABLED", "false")
os.environ.setdefault("LINKEDIN_CLIENT_ID", "")
os.environ.setdefault("LINKEDIN_CLIENT_SECRET", "")
os.environ.setdefault("LINKEDIN_VERSION", "202609")
