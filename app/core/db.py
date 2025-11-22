import os
from dotenv import load_dotenv
import motor.motor_asyncio
from pymongo.errors import PyMongoError

load_dotenv()

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
DB_NAME = os.getenv("DB_NAME", "klx_ai_db")

client = motor.motor_asyncio.AsyncIOMotorClient(MONGO_URI)
db = client[DB_NAME]


async def get_collection(name: str):
    """Get or create a Mongo collection safely."""
    try:
        existing = await db.list_collection_names()
        if name not in existing:
            await db.create_collection(name)
            print(f"✅ Created collection '{name}'")
        else:
            print(f"ℹ️ Using existing collection '{name}'")
        return db[name]
    except PyMongoError as e:
        print("❌ MongoDB collection error:", e)
        return None