import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
import os
from dotenv import load_dotenv

async def scout_db():
    load_dotenv()
    mongo_url = os.getenv("MONGO_URL")
    db_name = os.getenv("DB_NAME", "supportLoop")
    print(f"Scouting database: {db_name}")
    
    client = AsyncIOMotorClient(mongo_url)
    db = client[db_name]
    
    # Check drain_templates
    templates = await db.drain_templates.find({}, {"slug": 1, "name": 1}).to_list(100)
    print(f"Found {len(templates)} drain templates:")
    for t in templates:
        print(f" - {t.get('name')}: {t.get('slug')}")

if __name__ == "__main__":
    asyncio.run(scout_db())
