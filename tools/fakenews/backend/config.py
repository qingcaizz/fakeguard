import os
from dotenv import load_dotenv

load_dotenv()

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
MONGO_DB  = os.getenv("MONGO_DB", "fakenews_db")
PORT = int(os.getenv("PORT", 5002))
FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "*")
