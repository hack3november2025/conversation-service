import os
from dotenv import load_dotenv
import motor.motor_asyncio

load_dotenv()

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
DB_NAME = os.getenv("DB_NAME", "klx_ai_db")

try:
    # Use TLS options that Motor actually supports
    client = motor.motor_asyncio.AsyncIOMotorClient(
        MONGO_URI,
        tls=True,
        tlsAllowInvalidCertificates=True,
        tlsAllowInvalidHostnames=True,  # this replaces ssl_match_hostname
    )
    db = client[DB_NAME]
    cv_collection = db["cvs"]
    print("✅ MongoDB client initialized")
except Exception as e:
    print("⚠️  MongoDB connection failed:", e)
    client = db = cv_collection = None