# 🔐 BloodBuddy API Security Features

## Security Layers Implemented

### 1. ✅ Rate Limiting
Protects against DDoS attacks and API abuse.

| Endpoint | Limit |
|----------|-------|
| `/` (root) | 60/minute |
| `/health` | 30/minute |
| `/security-info` | 30/minute |
| `/blood-compatibility` | 100/minute |
| `/donors/smart-match` | 60/minute |
| `/donors` (list) | 60/minute |
| `/donors/{id}` (get) | 60/minute |
| `/donors` (POST) | 20/minute |
| `/donors/{id}/availability` | 30/minute |
| `/donors/{id}/donate` | 30/minute |
| `/donors/{id}` (DELETE) | 10/minute |
| `/stats` | 60/minute |

**Response when rate limit exceeded:**
```json
{
  "detail": "Rate limit exceeded. Max 100 requests per minute."
}
```

---

### 2. ✅ Input Validation

#### Blood Group Validation
Only accepts valid blood groups: `A+`, `A-`, `B+`, `B-`, `AB+`, `AB-`, `O+`, `O-`

```json
// Invalid input
{"detail": "Invalid blood group"}
```

#### Mobile Number Validation
- Must be 10 digits
- Must start with 6, 7, 8, or 9 (Indian mobile numbers)

```json
// Invalid input
{"detail": "Invalid mobile number. Must be 10-digit Indian number starting with 6-9"}
```

#### Donor Registration Validation
```python
class DonorCreate:
    name: str       # 2-100 characters
    age: int        # 18-65 years
    weight: float   # ≥45 kg
    bloodGroup: str # Valid blood group
    mobile: str     # Valid Indian mobile
    address: str    # 5-500 characters
```

---

### 3. ✅ Data Sanitization (XSS Protection)

All text inputs are sanitized to prevent:
- Script injection (`<script>` tags removed)
- SQL injection patterns (`;`, `'`, `"`, `\` removed)
- Input length limited to 500 characters

```python
def sanitize_input(text: str) -> str:
    text = re.sub(r'<[^>]*>', '', text)  # Remove HTML tags
    text = re.sub(r'[;\'"\\]', '', text)  # Remove SQL patterns
    return text.strip()[:500]
```

---

### 4. ✅ Privacy Masking

#### Phone Numbers
Full numbers are never exposed to API consumers.

| Original | Masked |
|----------|--------|
| 9876543210 | 98****3210 |
| 7012345678 | 70****5678 |

#### Location Coordinates
Rounded to ~1km precision for privacy.

| Original | Masked |
|----------|--------|
| 21.1458, 79.0882 | 21.15, 79.09 |

---

### 5. ✅ ID Format Validation

Donor IDs must match one of these patterns:
- MongoDB ObjectId: 24 hex characters (e.g., `507f1f77bcf86cd799439011`)
- Sample data: starts with `s` (e.g., `s1`, `s2`)
- Temporary: starts with `temp_` (e.g., `temp_1234567890`)

```json
// Invalid ID
{"detail": "Invalid donor ID format"}
```

---

### 6. ✅ Query Result Limits

- Maximum 100 results per query (even if higher limit requested)
- Prevents memory exhaustion attacks

---

## 🔒 Production Recommendations

### Environment Variables
Set these in your production environment:

```env
# Required for MongoDB Atlas
MONGODB_URI=mongodb+srv://user:password@cluster.mongodb.net/

# API Security
API_KEY=your-strong-api-key-here

# Frontend URL for CORS
FRONTEND_URL=https://your-app.web.app
```

### HTTPS (Handled by Render)
Render automatically provides:
- SSL/TLS encryption
- HTTPS redirects
- Certificate management

### Additional Security (Future Enhancements)

1. **JWT Authentication** - For user accounts
2. **API Key for Admin Endpoints** - For sensitive operations
3. **Request Logging** - For audit trails
4. **MongoDB Field-Level Encryption** - For sensitive data at rest

---

## Testing Security

### Check Security Status
```bash
curl http://localhost:8000/security-info
```

### Test Rate Limiting
```bash
for i in {1..35}; do curl -s -o /dev/null -w "%{http_code}\n" http://localhost:8000/health; done
# After 30 requests, you'll see 429 (Too Many Requests)
```

### Test Input Validation
```bash
# Invalid blood group
curl "http://localhost:8000/blood-compatibility?bloodGroup=XYZ"
# Response: {"detail": "Invalid blood group"}

# Invalid donor registration
curl -X POST -H "Content-Type: application/json" \
  -d '{"name":"A","age":10,"weight":30,"bloodGroup":"X","mobile":"123","address":"hi"}' \
  http://localhost:8000/donors
```

---

## Security Checklist ✅

- [x] Rate limiting per endpoint
- [x] Input validation for all fields
- [x] XSS/Script injection protection
- [x] SQL injection pattern filtering
- [x] Privacy masking for phone numbers
- [x] Location precision reduction
- [x] ID format validation
- [x] Query result limits
- [x] CORS properly configured
- [ ] JWT authentication (optional)
- [ ] API key for admin routes (optional)
- [ ] Request audit logging (optional)

---

*Last updated: February 2025*
*API Version: 2.1.0 - Secured*
