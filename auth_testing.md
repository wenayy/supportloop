# Auth Testing Playbook

## Test User Setup
Use admin credentials from /app/memory/test_credentials.md

## API Testing
```bash
API_URL=$(grep REACT_APP_BACKEND_URL /app/frontend/.env | cut -d '=' -f2)

# Login
curl -c cookies.txt -X POST "$API_URL/api/auth/login" -H "Content-Type: application/json" -d '{"email":"admin@drainloop.com","password":"DrainLoop2024!"}'

# Get user data
curl -b cookies.txt "$API_URL/api/auth/me"
```

## Browser Testing
Set cookie for automated testing:
```javascript
await page.context.add_cookies([{
    "name": "access_token",
    "value": "TOKEN_FROM_LOGIN",
    "domain": "drain-usdc.preview.emergentagent.com",
    "path": "/",
    "httpOnly": true,
    "secure": true,
    "sameSite": "Lax"
}]);
```
