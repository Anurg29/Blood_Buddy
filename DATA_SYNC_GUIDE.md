# 📊 Excel Data Auto-Sync Guide

## Your OneDrive Sheet
Your data is at: `https://1drv.ms/x/c/1C8B12FE7DBCA174/IQB8keA9GAtqSJhPlc2ynHoJAeFuSfBlDQ3hNlhHtE0OeV4`

## How to Sync Data

### Option 1: Manual Upload (Easiest)
1. Download your Excel file from OneDrive
2. Go to: `http://localhost:8000/sync/upload` (or your deployed URL)
3. Upload the file using the API

**Using curl:**
```bash
curl -X POST -F "file=@your_donors.xlsx" http://localhost:8000/sync/upload
```

**Using Python:**
```python
import requests

url = "http://localhost:8000/sync/upload"
files = {"file": open("your_donors.xlsx", "rb")}
response = requests.post(url, files=files)
print(response.json())
```

---

### Option 2: Power Automate (Automatic - Recommended)

Create a flow in Microsoft Power Automate to auto-sync when your sheet changes:

1. Go to [Power Automate](https://make.powerautomate.com/)
2. Create new flow → "Automated cloud flow"
3. Trigger: "When a file is modified" (OneDrive)
4. Action: "HTTP" request to your API

**Flow Steps:**
```
Trigger: When a file is modified in OneDrive
   ↓
Action: Get file content
   ↓
Action: HTTP POST to https://your-api.onrender.com/sync/upload
        Body: file content
```

---

### Option 3: Export to CSV & Use Webhook

1. In your Excel Online, go to **File → Export → Download as CSV**
2. Use a webhook service like Zapier or Make.com
3. When file changes → Send to `/sync/json` endpoint

---

## Required Excel Format

Your Excel sheet should have these columns:

| Column | Required | Example |
|--------|----------|---------|
| name | ✅ Yes | Anurag Rokade |
| bloodGroup | ✅ Yes | O+ |
| mobile | ✅ Yes | 9876543210 |
| age | Optional | 25 |
| weight | Optional | 68 |
| address | Optional | Nagpur, India |
| latitude | Optional | 21.1458 |
| longitude | Optional | 79.0882 |

**Blood Group Values:** A+, A-, B+, B-, AB+, AB-, O+, O-

---

## API Endpoints for Sync

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/sync/upload` | POST | Upload CSV/Excel/JSON file |
| `/sync/json` | POST | Send JSON array directly |
| `/sync/status` | GET | Check sync status |
| `/sync/template` | GET | Get format template |

---

## Example: Sync JSON Directly

If you export your sheet data as JSON:

```bash
curl -X POST http://localhost:8000/sync/json \
  -H "Content-Type: application/json" \
  -d '[
    {"name": "John Doe", "bloodGroup": "O+", "mobile": "9876543210", "address": "Mumbai"},
    {"name": "Jane Doe", "bloodGroup": "A-", "mobile": "8765432109", "address": "Delhi"}
  ]'
```

---

## Automatic Sync Script (Run Daily)

Save this as `auto_sync.py` and run it with cron/scheduler:

```python
import requests
import os

# Download from OneDrive (you'll need to set up auth)
# Or manually place updated file in sync folder

API_URL = os.getenv("API_URL", "http://localhost:8000")
FILE_PATH = "donors.csv"  # Your downloaded file

if os.path.exists(FILE_PATH):
    with open(FILE_PATH, "rb") as f:
        response = requests.post(f"{API_URL}/sync/upload", files={"file": f})
        print(response.json())
else:
    print("File not found")
```

**Schedule with cron (Linux/Mac):**
```bash
# Run every hour
0 * * * * /usr/bin/python3 /path/to/auto_sync.py
```

---

## Current Sync Status

Check your sync status:
```bash
curl http://localhost:8000/sync/status
```

Response:
```json
{
  "totalDonors": 5,
  "syncedFromExcel": 5,
  "lastSyncTime": "2026-02-12T16:03:00.858394"
}
```

---

## Important Notes

1. **Duplicate Handling:** If you add a donor with the same mobile number, it will UPDATE the existing record (not create duplicate)

2. **Data Validation:** Invalid blood groups or mobile numbers will be skipped

3. **Privacy:** Phone numbers are masked in API responses (98****3210)

4. **Rate Limit:** 10 uploads per minute maximum

---

*Last updated: February 2026*
