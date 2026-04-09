"""
DrainLoop Database Connection
"""

from motor.motor_asyncio import AsyncIOMotorClient
from config import MONGO_URL, DB_NAME

# Robust connection settings for Atlas on macOS (increased patience)
client = AsyncIOMotorClient(
    MONGO_URL,
    serverSelectionTimeoutMS=30000,
    connectTimeoutMS=20000,
    socketTimeoutMS=45000,
    retryWrites=True,
    w="majority"
)
db = client[DB_NAME]
