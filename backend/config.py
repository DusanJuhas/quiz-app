import os
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg2://postgres:postgres@localhost:5432/quizdb"
)
ADMIN_TOKEN = os.getenv("ADMIN_TOKEN", "change-me")