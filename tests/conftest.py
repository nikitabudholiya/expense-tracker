import os

# Must be set before the app is imported. Tests use a throwaway SQLite file.
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test.db"
