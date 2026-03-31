# DrainLoop - Payment Loop Platform PRD

## Original Problem Statement
Build a full-stack web application that enables creators to generate "drain-style" payment experiences using looped, user-initiated payments. Suby.fi as payment processor (card + crypto -> USDC payouts).

## Architecture
- **Backend**: FastAPI (Python) + MongoDB
- **Frontend**: React + Tailwind CSS + Shadcn UI
- **Payment Processor**: Suby.fi (API at https://api.suby.fi/api)
- **Auth**: JWT (email/password) + Emergent Google OAuth

## User Personas
1. **Creator** - Signs up, creates drain templates, earns from payments, withdraws
2. **Payer/User** - Opens drain link, starts session, makes repeated payments

## Core Requirements
- Creators create customizable "drain links" with amount options
- Users open link, start session, pay repeatedly at their own pace
- Each payment manually triggered (no auto-debit)
- Platform takes 20% commission (configurable)
- Creator earnings tracked internally, withdrawn later
- Ledger system as source of truth

## What's Been Implemented (March 31, 2026)
### Backend
- [x] Auth: JWT email/password + Emergent Google OAuth
- [x] Drain templates: CRUD with Suby.fi product creation per amount
- [x] Sessions: Create/Get/Stop for payment loops
- [x] Payments: Create via Suby API with checkout URL redirect
- [x] Webhook handler: HMAC-SHA256 signature verification, duplicate prevention
- [x] Ledger system: Full transaction tracking with commission split
- [x] Balance/Withdrawals: Track earnings, manual withdrawal requests
- [x] Brute force protection, admin seeding, DB indexes

### Frontend
- [x] Landing page with login/register + Google OAuth
- [x] Creator Dashboard: Stats, drain management, ledger, withdrawals
- [x] Public Drain page: Shareable link with session start
- [x] Session page: Payment loop UI with PAY button, amount selector, stop
- [x] Dark professional financial services theme

## Known Issues / Setup Required
- Suby.fi merchant account needs: merchant verification (for CARD payments) + EVM address configuration (for CRYPTO payments) in Suby dashboard
- Webhooks need Suby dashboard configuration to point to: https://suby-payments.preview.emergentagent.com/api/webhooks/suby

## Prioritized Backlog
### P0 (Critical)
- Configure Suby.fi merchant verification and EVM wallet address
- Configure Suby webhook URL in Suby dashboard

### P1 (Important)
- Real-time session updates (WebSocket/polling instead of page refresh)
- Email notifications for creators on new payments
- Drain template editing (currently only create/delete)

### P2 (Nice to have)
- Admin panel for managing withdrawals
- Analytics dashboard (charts, trends)
- Custom branding per drain template
- Multi-currency support

## Key Configuration
- Commission split: PLATFORM_FEE_PERCENT=20, CREATOR_SHARE_PERCENT=80 (in backend .env)
- Admin: admin@drainloop.com / DrainLoop2024!
