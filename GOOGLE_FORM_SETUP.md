# 🔗 Connect Google Form to MongoDB

## Step-by-Step Guide

### Step 1: Open Your Google Form
1. Go to your form: https://docs.google.com/forms/d/e/1FAIpQLSeUiEjEIGldU725_MrUrZPGUn9oUo1ZOKULrpcJu4VUkCS5MA/viewform
2. Click the **3 dots menu** (⋮) → **Script editor**

Or go directly to: https://script.google.com

---

### Step 2: Add Apps Script Code

Replace all code in the script editor with:

```javascript
// ============================================
// BLOOD BUDDY - GOOGLE FORM TO MONGODB WEBHOOK
// ============================================

// 🔴 IMPORTANT: Replace with your deployed API URL
const WEBHOOK_URL = "https://your-api.onrender.com/webhook/google-form";
// For local testing: "http://localhost:8000/webhook/google-form"

function onFormSubmit(e) {
  try {
    // Get form response
    const response = e.response;
    const itemResponses = response.getItemResponses();
    
    // Build data object
    const data = {};
    
    itemResponses.forEach(function(itemResponse) {
      const title = itemResponse.getItem().getTitle();
      const answer = itemResponse.getResponse();
      
      // Map form fields to API fields
      if (title.includes("Full Name") || title.includes("Name")) {
        data.name = answer;
      } else if (title.includes("Mobile") || title.includes("Phone")) {
        data.mobile = answer;
      } else if (title.includes("Blood Group")) {
        data.bloodGroup = answer;
      } else if (title.includes("Address") || title.includes("Location")) {
        data.address = answer;
      } else if (title.includes("Weight")) {
        data.weight = answer;
      } else if (title.includes("disease")) {
        // Handle checkbox array
        data.diseases = Array.isArray(answer) ? answer.join(", ") : answer;
      }
    });
    
    // Add timestamp
    data.timestamp = new Date().toISOString();
    
    console.log("Sending data:", JSON.stringify(data));
    
    // Send to webhook
    const options = {
      method: "POST",
      contentType: "application/json",
      payload: JSON.stringify(data),
      muteHttpExceptions: true
    };
    
    const result = UrlFetchApp.fetch(WEBHOOK_URL, options);
    const responseCode = result.getResponseCode();
    const responseText = result.getContentText();
    
    console.log("Response code:", responseCode);
    console.log("Response:", responseText);
    
    // Log result
    if (responseCode === 200) {
      const jsonResponse = JSON.parse(responseText);
      if (jsonResponse.success) {
        console.log("✅ Donor registered successfully! ID:", jsonResponse.donorId);
      } else {
        console.error("❌ Registration failed:", jsonResponse.error);
      }
    } else {
      console.error("❌ HTTP Error:", responseCode);
    }
    
  } catch (error) {
    console.error("Script error:", error.toString());
  }
}

// Test function - Run this to verify script works
function testWebhook() {
  const testData = {
    name: "Test User",
    mobile: "9876543210",
    bloodGroup: "O+",
    address: "Test Address, City",
    weight: 65,
    diseases: "",
    timestamp: new Date().toISOString()
  };
  
  const options = {
    method: "POST",
    contentType: "application/json",
    payload: JSON.stringify(testData),
    muteHttpExceptions: true
  };
  
  try {
    const result = UrlFetchApp.fetch(WEBHOOK_URL, options);
    console.log("Test Response Code:", result.getResponseCode());
    console.log("Test Response:", result.getContentText());
  } catch (error) {
    console.error("Test Error:", error.toString());
  }
}
```

---

### Step 3: Set Up Trigger

1. In Apps Script, click **Triggers** (clock icon) on the left
2. Click **+ Add Trigger**
3. Configure:
   - **Function**: `onFormSubmit`
   - **Event source**: `From form`
   - **Event type**: `On form submit`
4. Click **Save**
5. Authorize the script when prompted

---

### Step 4: Update Webhook URL

After deploying your API to Render:

1. Replace `WEBHOOK_URL` in the script with your Render URL:
   ```javascript
   const WEBHOOK_URL = "https://bloodbuddy-api.onrender.com/webhook/google-form";
   ```

2. Save the script

---

### Step 5: Test It!

1. In Apps Script, run `testWebhook()` function
2. Check the logs (View → Logs)
3. Submit a test response in your Google Form
4. Check MongoDB Atlas for new entry

---

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/webhook/google-form` | POST | Receive form submissions |
| `/webhook/test` | GET | Test webhook status |

---

## Form Field Mapping

| Google Form Field | API Field |
|-------------------|-----------|
| Full Name | `name` |
| Mobile Number | `mobile` |
| Blood Group | `bloodGroup` |
| Address / Location | `address` |
| Weight (in kg) | `weight` |
| Do you have any disease? | `diseases` |

---

## Testing Locally

Before deploying, test with local server:

```bash
# Start server
cd backend && python -m uvicorn main:app --host 0.0.0.0 --port 8000

# Test webhook
curl -X POST http://localhost:8000/webhook/google-form \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Test User",
    "mobile": "9876543210", 
    "bloodGroup": "O+",
    "address": "Mumbai, India",
    "weight": 70
  }'
```

---

## Troubleshooting

### Form submissions not appearing in MongoDB?

1. Check Apps Script logs (View → Logs)
2. Verify WEBHOOK_URL is correct
3. Make sure trigger is set up
4. Check API logs on Render

### "Mobile number must be 10 digits" error?

Make sure form validation requires 10-digit number.

### Donor marked as ineligible?

If donor selected diseases like HIV, Hepatitis B/C, or Heart Disease, they're automatically marked as unavailable for safety.

---

*Last updated: February 2026*
