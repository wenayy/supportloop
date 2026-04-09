import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
import os
from dotenv import load_dotenv

async def check_db():
    load_dotenv()
    mongo_url = os.getenv("MONGO_URL")
    print(f"Testing connection to: {mongo_url}")
    
    client = AsyncIOMotorClient(mongo_url, serverSelectionTimeoutMS=10000)
    try:
        # The 'ping' command is cheap and does not require auth
        await client.admin.command('ping')
        print("✅ SUCCESS: Successfully reached and pinged MongoDB Atlas!")
    except Exception as e:
        print(f"❌ FAILURE: Could not connect to MongoDB Atlas.")
        print(f"Error Details: {e}")

if __name__ == "__main__":
    asyncio.run(check_db())
