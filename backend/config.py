"""
DrainLoop Configuration
=======================
All values loaded from environment variables (.env file).
"""

from dotenv import load_dotenv
from pathlib import Path
import os

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB
MONGO_URL = os.environ['MONGO_URL']
DB_NAME = os.environ['DB_NAME']

# Suby.fi API
SUBY_API_KEY = os.environ.get('SUBY_API_KEY', '')
SUBY_WEBHOOK_SECRET = os.environ.get('SUBY_WEBHOOK_SECRET', '')
SUBY_API_URL = os.environ.get('SUBY_API_URL', 'https://api.suby.fi')

# JWT
JWT_SECRET = os.environ.get('JWT_SECRET', '')
JWT_ALGORITHM = "HS256"

# Platform commission (modify to change revenue split)
PLATFORM_FEE_PERCENT = int(os.environ.get('PLATFORM_FEE_PERCENT', '20'))
CREATOR_SHARE_PERCENT = int(os.environ.get('CREATOR_SHARE_PERCENT', '80'))

# Payment methods: "CRYPTO" or "CARD,CRYPTO"
SUBY_PAYMENT_METHODS = [m.strip() for m in os.environ.get('SUBY_PAYMENT_METHODS', 'CRYPTO').split(',')]

# Frontend URL for redirects
FRONTEND_URL = os.environ.get('FRONTEND_URL', 'http://localhost:3000')

# Admin credentials for seeding
ADMIN_EMAIL = os.environ.get('ADMIN_EMAIL', 'admin@drainloop.com')
ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD', 'DrainLoop2024!')
