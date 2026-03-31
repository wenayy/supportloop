# DrainLoop - Product Requirements Document

## Original Problem Statement
Build a full-stack web application ("DrainLoop") that enables creators to generate "drain-style" payment experiences using looped, user-initiated payments. Suby.fi is the payment processor (Card + Crypto → USDC payouts). Users make manual repeated payments in a session, the platform takes a 20% commission, and creators earn 80% which they can withdraw later.

## Core Requirements
- Creator Dashboard to create drains and withdraw earnings
- Public Session Page for looped payments
- Admin Panel to process withdrawals
- Ledger system to track every transaction
- Backend: FastAPI (Python) + MongoDB. Frontend: React. Dark theme, professional financial aesthetic

## User Personas
- **Creators**: Set up drain templates, share links, earn 80% of payments, withdraw to crypto wallets
- **Payers**: Visit drain links, make repeated payments in sessions
- **Admins**: View platform stats, process/reject withdrawal requests

## Tech Stack
- Frontend: React SPA, Tailwind CSS, Shadcn UI, Axios
- Backend: FastAPI, Motor (Async MongoDB), HTTPX (Suby API), PyJWT, bcrypt
- Database: MongoDB
- Auth: JWT (email/password) + Emergent Google OAuth
- Payments: Suby.fi (Crypto; Card pending KYC)

## Architecture (Post-Refactor)
```
/app/backend/
├── config.py              # Environment variable loading
├── database.py            # MongoDB connection
├── server.py              # Slim entry: app setup, middleware, startup
├── models/schemas.py      # Pydantic request/response models
├── routes/
│   ├── auth.py            # Registration, login, logout, refresh, Google OAuth
│   ├── drains.py          # CRUD for drain templates
│   ├── sessions.py        # Payment session management
│   ├── payments.py        # Suby.fi payment creation
│   ├── webhooks.py        # Webhook handler (Standard Webhooks verification)
│   ├── balance.py         # Balance, ledger, dashboard stats
│   ├── profile.py         # Wallet management
│   ├── withdrawals.py     # Creator withdrawal requests
│   └── admin.py           # Admin panel endpoints
└── utils/
    ├── auth_helpers.py    # Password hashing, JWT, get_current_user
    └── webhook_verification.py  # Standard Webhooks HMAC-SHA256 verification
```

## What's Been Implemented
- [x] JWT + Google OAuth authentication
- [x] Creator Dashboard (drain creation, stats, withdrawal requests, wallet setup)
- [x] Public Drain Session Page with payment looping
- [x] Suby.fi integration (product creation, checkout, webhooks)
- [x] Ledger system with commission tracking (80/20 split)
- [x] Admin Panel for platform stats and withdrawal management
- [x] Webhook signature verification (Standard Webhooks spec)
- [x] Backend modular refactoring (routes/, models/, utils/)
- [x] Cookie security fix (secure=True for HTTPS)
- [x] Dark theme, professional financial aesthetic

## DB Schema
- `users`: {user_id, email, role, balance, provider, wallet_address, wallet_network}
- `drain_templates`: {slug, creator_id, name, amounts, mode, max_limit, suby_products, active}
- `sessions`: {session_id, template_slug, total_spent, payments_count, status}
- `ledger`: {ledger_id, payment_id, session_id, amount, platform_fee, creator_earning, status}
- `withdrawals`: {withdrawal_id, creator_id, amount, wallet_address, status}

## Prioritized Backlog
### P1
- Re-enable CARD payments once Suby.fi KYC/Merchant Verification is complete (update .env: SUBY_PAYMENT_METHODS="CARD,CRYPTO")

### P2
- Automated USDC payouts to creators (on-chain or Suby split settlements)

## Admin Access
- Seeded admin: admin@drainloop.com / DrainLoop2024!
- Google OAuth admins: lavish20svj@gmail.com, vinayjjoshi.310@gmail.com (manually set in MongoDB)
