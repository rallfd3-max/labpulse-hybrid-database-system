import os

DATABASE_URL = os.environ.get(
    "DATABASE_URL", "postgresql+psycopg://labpulse:labpulse@localhost:5432/labpulse"
)
MONGO_URL = os.environ.get("MONGO_URL", "mongodb://localhost:27017")
REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
JWT_SECRET = os.environ.get("JWT_SECRET", "")
SIMULATOR_API_KEY = os.environ.get("SIMULATOR_API_KEY", "")
