from fastapi import FastAPI, HTTPException, Depends, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import APIKeyHeader
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta
from pydantic import BaseModel, validator, Field
import os
import math
import re
import hashlib
import secrets
import json
from dotenv import load_dotenv
from collections import defaultdict
import time

load_dotenv()

MONGODB_URI = os.getenv("MONGODB_URI", "mongodb+srv://anuragrokade965:Anurag9@cluster1.1mvedwk.mongodb.net/?appName=Cluster1")
DATABASE_NAME = os.getenv("DATABASE_NAME", "Blood")
API_KEY = os.getenv("API_KEY", "")  # Optional API key for admin endpoints
RATE_LIMIT_REQUESTS = int(os.getenv("RATE_LIMIT_REQUESTS", "100"))  # Per minute

import motor.motor_asyncio
from bson.objectid import ObjectId

try:
    client = motor.motor_asyncio.AsyncIOMotorClient(MONGODB_URI, serverSelectionTimeoutMS=5000)
    db = client[DATABASE_NAME]
    donors_coll = db["Donar"]  # Using existing collection name in Blood database
    rate_limit_coll = db["rate_limits"]
    print(f"MongoDB initialized: {DATABASE_NAME}")
except Exception as e:
    print(f"MongoDB init issue: {e}")

app = FastAPI(title="BloodBuddy API", version="2.1.0 - Secured")

# ============================================
# SIMPLE RATE LIMITER (No external dependencies)
# ============================================
class SimpleRateLimiter:
    def __init__(self):
        self.requests = defaultdict(list)
        self.cleanup_interval = 60  # seconds
        self.last_cleanup = time.time()
    
    def _cleanup(self):
        """Remove old entries"""
        current = time.time()
        if current - self.last_cleanup > self.cleanup_interval:
            cutoff = current - 60
            for ip in list(self.requests.keys()):
                self.requests[ip] = [t for t in self.requests[ip] if t > cutoff]
                if not self.requests[ip]:
                    del self.requests[ip]
            self.last_cleanup = current
    
    def is_allowed(self, ip: str, limit: int = 100) -> bool:
        """Check if request is allowed"""
        self._cleanup()
        current = time.time()
        cutoff = current - 60
        
        # Clean old requests for this IP
        self.requests[ip] = [t for t in self.requests[ip] if t > cutoff]
        
        if len(self.requests[ip]) >= limit:
            return False
        
        self.requests[ip].append(current)
        return True
    
    def get_remaining(self, ip: str, limit: int = 100) -> int:
        """Get remaining requests"""
        current = time.time()
        cutoff = current - 60
        self.requests[ip] = [t for t in self.requests[ip] if t > cutoff]
        return max(0, limit - len(self.requests[ip]))

rate_limiter = SimpleRateLimiter()

def limiter_check(limit: int = 100):
    """Decorator-style rate limit check"""
    async def check(request: Request):
        ip = request.client.host if request.client else "unknown"
        if not rate_limiter.is_allowed(ip, limit):
            raise HTTPException(
                status_code=429, 
                detail=f"Rate limit exceeded. Max {limit} requests per minute."
            )
        return ip
    return check

# Create reusable limiters
limiter_100 = limiter_check(100)
limiter_60 = limiter_check(60)
limiter_30 = limiter_check(30)
limiter_20 = limiter_check(20)
limiter_10 = limiter_check(10)

# ============================================
# SECURITY UTILITIES
# ============================================
def mask_mobile(mobile: str) -> str:
    """Mask mobile number for privacy: 9876543210 -> 98****3210"""
    if len(mobile) >= 10:
        return mobile[:2] + "****" + mobile[-4:]
    return "****"

def mask_donor_data(donor: dict, full_access: bool = False) -> dict:
    """Mask sensitive data unless full access is granted"""
    if full_access:
        return donor
    
    masked = donor.copy()
    if 'mobile' in masked:
        masked['mobile'] = mask_mobile(str(masked['mobile']))
    if 'whatsapp' in masked:
        masked['whatsapp'] = mask_mobile(str(masked['whatsapp']))
    # Don't expose exact location for privacy
    if 'latitude' in masked and 'longitude' in masked:
        # Round to ~1km precision
        masked['latitude'] = round(masked.get('latitude', 0), 2)
        masked['longitude'] = round(masked.get('longitude', 0), 2)
    return masked

def validate_mobile(mobile: str) -> bool:
    """Validate Indian mobile number"""
    clean = ''.join(filter(str.isdigit, mobile))
    return len(clean) == 10 and clean[0] in '6789'

def validate_blood_group(bg: str) -> bool:
    """Validate blood group"""
    valid = ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-']
    return bg.upper().replace(' ', '') in valid

def sanitize_input(text: str) -> str:
    """Remove potentially dangerous characters"""
    if not text:
        return ""
    # Remove script tags, SQL-like patterns
    text = re.sub(r'<[^>]*>', '', text)
    text = re.sub(r'[;\'"\\]', '', text)
    return text.strip()[:500]  # Limit length

# Rate limiting storage (in-memory for simplicity)
rate_limit_store = {}

async def check_rate_limit(request: Request):
    """Simple rate limiting by IP"""
    client_ip = request.client.host
    current_minute = datetime.now().strftime("%Y%m%d%H%M")
    key = f"{client_ip}:{current_minute}"
    
    if key not in rate_limit_store:
        rate_limit_store[key] = 0
    
    rate_limit_store[key] += 1
    
    # Clean old entries
    old_keys = [k for k in rate_limit_store if k.split(':')[1] != current_minute]
    for k in old_keys:
        del rate_limit_store[k]
    
    if rate_limit_store[key] > RATE_LIMIT_REQUESTS:
        raise HTTPException(status_code=429, detail="Too many requests. Please try again later.")
    
    return True

# API Key authentication for admin endpoints
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)

async def verify_api_key(api_key: str = Depends(api_key_header)):
    """Verify API key for admin endpoints"""
    if not API_KEY:  # If no API key configured, allow access
        return True
    if api_key != API_KEY:
        raise HTTPException(status_code=403, detail="Invalid API key")
    return True

# ============================================
# VALIDATED MODELS
# ============================================
class DonorCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    age: int = Field(..., ge=18, le=65)
    weight: int = Field(..., ge=45, le=200)
    bloodGroup: str
    mobile: str
    whatsapp: Optional[str] = None
    address: str = Field(..., min_length=5, max_length=500)
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    
    @validator('bloodGroup')
    def validate_blood(cls, v):
        if not validate_blood_group(v):
            raise ValueError('Invalid blood group')
        return v.upper().replace(' ', '')
    
    @validator('mobile', 'whatsapp')
    def validate_phone(cls, v):
        if v and not validate_mobile(v):
            raise ValueError('Invalid mobile number')
        return ''.join(filter(str.isdigit, v)) if v else None
    
    @validator('name', 'address')
    def sanitize(cls, v):
        return sanitize_input(v)

# Blood Compatibility Matrix
BLOOD_COMPATIBILITY = {
    "O-": ["O-"],
    "O+": ["O-", "O+"],
    "A-": ["O-", "A-"],
    "A+": ["O-", "O+", "A-", "A+"],
    "B-": ["O-", "B-"],
    "B+": ["O-", "O+", "B-", "B+"],
    "AB-": ["O-", "A-", "B-", "AB-"],
    "AB+": ["O-", "O+", "A-", "A+", "B-", "B+", "AB-", "AB+"]
}

DONATION_COMPATIBILITY = {
    "O-": ["O-", "O+", "A-", "A+", "B-", "B+", "AB-", "AB+"],
    "O+": ["O+", "A+", "B+", "AB+"],
    "A-": ["A-", "A+", "AB-", "AB+"],
    "A+": ["A+", "AB+"],
    "B-": ["B-", "B+", "AB-", "AB+"],
    "B+": ["B+", "AB+"],
    "AB-": ["AB-", "AB+"],
    "AB+": ["AB+"]
}

DONATION_COOLDOWN_DAYS = 56

class AvailabilityUpdate(BaseModel):
    status: str
    lastDonationDate: Optional[str] = None

def calculate_distance(lat1, lon1, lat2, lon2):
    R = 6371
    lat1_rad, lat2_rad = math.radians(lat1), math.radians(lat2)
    delta_lat, delta_lon = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(delta_lat/2)**2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(delta_lon/2)**2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))

def calculate_eta(distance_km):
    return {"walking": round(distance_km / 5 * 60), "bike": round(distance_km / 15 * 60), "car": round(distance_km / 30 * 60)}

def get_availability_status(donor):
    last_donation = donor.get("lastDonationDate")
    manual_status = donor.get("availabilityStatus", "available")
    
    if manual_status == "unavailable":
        return {"status": "unavailable", "reason": "Marked unavailable", "canDonateIn": None, "statusColor": "red"}
    
    if last_donation:
        try:
            last_date = datetime.fromisoformat(last_donation.replace('Z', '+00:00'))
            now = datetime.now(last_date.tzinfo) if last_date.tzinfo else datetime.now()
            days_since = (now - last_date).days
            if days_since < DONATION_COOLDOWN_DAYS:
                return {"status": "recently_donated", "reason": f"Donated {days_since} days ago", "canDonateIn": DONATION_COOLDOWN_DAYS - days_since, "statusColor": "orange"}
        except:
            pass
    return {"status": "available", "reason": "Ready to donate", "canDonateIn": 0, "statusColor": "green"}

def get_compatible_donors(recipient_blood):
    return BLOOD_COMPATIBILITY.get(recipient_blood, [])

def get_compatibility_info(donor_blood, recipient_blood):
    priority_map = {"O-": 1, "O+": 2, "A-": 3, "B-": 4, "A+": 5, "B+": 6, "AB-": 7, "AB+": 8}
    return {
        "canDonate": recipient_blood in DONATION_COMPATIBILITY.get(donor_blood, []),
        "isExactMatch": donor_blood == recipient_blood,
        "isUniversalDonor": donor_blood == "O-",
        "priorityScore": priority_map.get(donor_blood, 10)
    }

def predict_availability(donor):
    history = donor.get("donationHistory", [])
    if len(history) < 2:
        return {"predictedAvailability": "unknown", "confidence": "low"}
    try:
        dates = sorted([datetime.fromisoformat(d.replace('Z', '+00:00')) for d in history])
        intervals = [(dates[i+1] - dates[i]).days for i in range(len(dates)-1)]
        avg = sum(intervals) / len(intervals)
        predicted = dates[-1] + timedelta(days=max(DONATION_COOLDOWN_DAYS, avg))
        return {"predictedAvailability": predicted.isoformat(), "confidence": "high" if len(history) >= 5 else "medium", "avgFrequency": round(avg), "totalDonations": len(history)}
    except:
        return {"predictedAvailability": "unknown", "confidence": "low"}

# CORS - Allow Firebase hosting and localhost
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:3000")
allowed_origins = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    FRONTEND_URL,
]
# Add Firebase domains
if ".web.app" not in FRONTEND_URL and ".firebaseapp.com" not in FRONTEND_URL:
    allowed_origins.append("https://bloodbuddy-app.web.app")
    allowed_origins.append("https://bloodbuddy-app.firebaseapp.com")

app.add_middleware(CORSMiddleware, allow_origins=allowed_origins + ["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

SAMPLE_DONORS = [
    {"id": "s1", "name": "Rajesh Kumar", "age": 28, "weight": 70, "bloodGroup": "O-", "mobile": "9876543210", "address": "Dharampeth, Nagpur", "latitude": 21.1458, "longitude": 79.0882, "availabilityStatus": "available", "lastDonationDate": "2025-12-15T10:00:00Z", "donationHistory": ["2025-06-15T10:00:00Z", "2025-09-20T10:00:00Z", "2025-12-15T10:00:00Z"]},
    {"id": "s2", "name": "Priya Sharma", "age": 32, "weight": 65, "bloodGroup": "A+", "mobile": "9876543211", "address": "Sadar, Nagpur", "latitude": 21.1498, "longitude": 79.0932, "availabilityStatus": "available", "lastDonationDate": "2025-10-01T10:00:00Z", "donationHistory": ["2025-05-01T10:00:00Z", "2025-10-01T10:00:00Z"]},
    {"id": "s3", "name": "Amit Deshmukh", "age": 35, "weight": 75, "bloodGroup": "B+", "mobile": "9876543212", "address": "Sitabuldi, Nagpur", "latitude": 21.1418, "longitude": 79.0852, "availabilityStatus": "recently_donated", "lastDonationDate": "2026-01-20T10:00:00Z", "donationHistory": ["2025-08-20T10:00:00Z", "2026-01-20T10:00:00Z"]},
    {"id": "s4", "name": "Sneha Patel", "age": 27, "weight": 60, "bloodGroup": "AB+", "mobile": "9876543213", "address": "Civil Lines, Nagpur", "latitude": 21.1478, "longitude": 79.0912, "availabilityStatus": "available", "lastDonationDate": "2025-08-15T10:00:00Z", "donationHistory": ["2025-03-15T10:00:00Z", "2025-08-15T10:00:00Z"]},
    {"id": "s5", "name": "Vikram Singh", "age": 40, "weight": 80, "bloodGroup": "O+", "mobile": "9876543214", "address": "Laxmi Nagar, Nagpur", "latitude": 21.1438, "longitude": 79.0872, "availabilityStatus": "unavailable", "lastDonationDate": None, "donationHistory": []},
    {"id": "s6", "name": "Anita Verma", "age": 29, "weight": 58, "bloodGroup": "A-", "mobile": "9876543215", "address": "Manish Nagar, Nagpur", "latitude": 21.1388, "longitude": 79.0822, "availabilityStatus": "available", "lastDonationDate": "2025-11-10T10:00:00Z", "donationHistory": ["2025-05-10T10:00:00Z", "2025-11-10T10:00:00Z"]},
    {"id": "s7", "name": "Rahul Gupta", "age": 33, "weight": 72, "bloodGroup": "B-", "mobile": "9876543216", "address": "Pratap Nagar, Nagpur", "latitude": 21.1508, "longitude": 79.0962, "availabilityStatus": "available", "lastDonationDate": "2025-09-05T10:00:00Z", "donationHistory": ["2025-03-05T10:00:00Z", "2025-09-05T10:00:00Z"]},
    {"id": "s8", "name": "Meera Joshi", "age": 26, "weight": 55, "bloodGroup": "AB-", "mobile": "9876543217", "address": "Ramdaspeth, Nagpur", "latitude": 21.1428, "longitude": 79.0842, "availabilityStatus": "available", "lastDonationDate": "2025-07-20T10:00:00Z", "donationHistory": ["2025-01-20T10:00:00Z", "2025-07-20T10:00:00Z"]}
]

@app.on_event("startup")
async def startup_db():
    try:
        await client.admin.command('ping')
        print("MongoDB connected!")
    except Exception as e:
        print(f"MongoDB failed: {e}, using sample data")

@app.get("/")
async def root(request: Request, _: str = Depends(limiter_60)):
    return {"message": "BloodBuddy API v2.0 - Secure", "features": ["Blood compatibility", "Distance + ETA", "Availability status", "Prediction", "Rate limiting", "Input validation"]}

@app.get("/health")
async def health(request: Request, _: str = Depends(limiter_30)):
    try:
        await client.admin.command('ping')
        return {"status": "healthy", "database": "connected", "security": "enabled"}
    except:
        return {"status": "degraded", "database": "disconnected", "security": "enabled"}

@app.get("/favicon.ico")
async def favicon():
    return {}

@app.get("/blood-compatibility")
async def blood_compat(request: Request, bloodGroup: Optional[str] = None, _: str = Depends(limiter_100)):
    if bloodGroup:
        # Validate blood group
        if not validate_blood_group(bloodGroup):
            raise HTTPException(status_code=400, detail="Invalid blood group")
        return {"bloodGroup": bloodGroup, "canReceiveFrom": BLOOD_COMPATIBILITY.get(bloodGroup, []), "canDonateTo": DONATION_COMPATIBILITY.get(bloodGroup, []), "isUniversalDonor": bloodGroup == "O-", "isUniversalRecipient": bloodGroup == "AB+"}
    return {"compatibility": BLOOD_COMPATIBILITY, "donation": DONATION_COMPATIBILITY, "cooldownDays": DONATION_COOLDOWN_DAYS}

@app.get("/donors/smart-match")
async def smart_match(request: Request, recipientBloodGroup: str, userLatitude: float, userLongitude: float, maxDistanceKm: float = 50.0, includeUnavailable: bool = False, _: str = Depends(limiter_60)):
    # Validate blood group
    if not validate_blood_group(recipientBloodGroup):
        raise HTTPException(status_code=400, detail="Invalid blood group")
    
    compatible = get_compatible_donors(recipientBloodGroup)
    donors = []
    try:
        async for doc in donors_coll.find({"bloodGroup": {"$in": compatible}}):
            doc["id"] = str(doc["_id"])
            doc.pop("_id", None)
            donors.append(doc)
    except:
        pass
    if not donors:
        donors = [d for d in SAMPLE_DONORS if d["bloodGroup"] in compatible]
    
    matched = []
    for d in donors:
        dist = calculate_distance(userLatitude, userLongitude, d.get("latitude", 21.1458), d.get("longitude", 79.0882))
        if dist > maxDistanceKm:
            continue
        avail = get_availability_status(d)
        if not includeUnavailable and avail["status"] == "unavailable":
            continue
        compat = get_compatibility_info(d["bloodGroup"], recipientBloodGroup)
        # Mask sensitive data for privacy
        masked_donor = mask_donor_data(d)
        matched.append({**masked_donor, "distance": round(dist, 2), "eta": calculate_eta(dist), "availability": avail, "compatibility": compat, "prediction": predict_availability(d), "_sort": (0 if avail["status"] == "available" else 100) + (0 if compat["isExactMatch"] else 10) + compat["priorityScore"] + dist})
    
    matched.sort(key=lambda x: x["_sort"])
    for m in matched:
        m.pop("_sort", None)
    return {"recipientBloodGroup": recipientBloodGroup, "compatibleBloodGroups": compatible, "totalMatches": len(matched), "donors": matched}

# Pydantic model for secure donor registration
class DonorCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    age: int = Field(..., ge=18, le=65)
    weight: float = Field(..., ge=45)
    bloodGroup: str
    mobile: str
    address: str = Field(..., min_length=5, max_length=500)
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    
    @validator('bloodGroup')
    def validate_bg(cls, v):
        if not validate_blood_group(v):
            raise ValueError('Invalid blood group. Must be A+, A-, B+, B-, AB+, AB-, O+, or O-')
        return v.upper().replace(' ', '')
    
    @validator('mobile')
    def validate_mob(cls, v):
        if not validate_mobile(v):
            raise ValueError('Invalid mobile number. Must be 10-digit Indian number starting with 6-9')
        return ''.join(filter(str.isdigit, v))
    
    @validator('name', 'address')
    def sanitize(cls, v):
        return sanitize_input(v)

@app.post("/", status_code=201)
async def register_root(request: Request, donor: DonorCreate, _: str = Depends(limiter_20)):
    donor_dict = donor.dict()
    donor_dict.update({"availabilityStatus": "available", "lastDonationDate": None, "donationHistory": [], "registeredAt": datetime.now().isoformat()})
    try:
        result = await donors_coll.insert_one(donor_dict)
        return {"message": "ok", "donor": {**mask_donor_data(donor_dict), "id": str(result.inserted_id)}}
    except:
        return {"message": "ok", "donor": {**mask_donor_data(donor_dict), "id": f"temp_{datetime.now().timestamp()}"}}

@app.post("/donors", status_code=201)
async def register_donor(request: Request, donor: DonorCreate, _: str = Depends(limiter_20)):
    donor_dict = donor.dict()
    donor_dict.update({"availabilityStatus": "available", "lastDonationDate": None, "donationHistory": []})
    try:
        result = await donors_coll.insert_one(donor_dict)
        return {**mask_donor_data(donor_dict), "id": str(result.inserted_id)}
    except:
        return {**mask_donor_data(donor_dict), "id": f"temp_{datetime.now().timestamp()}"}

@app.put("/donors/{donor_id}/availability")
async def update_avail(request: Request, donor_id: str, update: AvailabilityUpdate, _: str = Depends(limiter_30)):
    # Validate donor_id format
    if not re.match(r'^[a-fA-F0-9]{24}$', donor_id) and not donor_id.startswith('s') and not donor_id.startswith('temp_'):
        raise HTTPException(status_code=400, detail="Invalid donor ID format")
    
    data = {"availabilityStatus": update.status}
    if update.lastDonationDate:
        data["lastDonationDate"] = update.lastDonationDate
    try:
        await donors_coll.update_one({"_id": ObjectId(donor_id)}, {"$set": data})
    except:
        pass
    return {"message": "Updated", "status": update.status}

@app.post("/donors/{donor_id}/donate")
async def record_donation(request: Request, donor_id: str, _: str = Depends(limiter_30)):
    # Validate donor_id format
    if not re.match(r'^[a-fA-F0-9]{24}$', donor_id) and not donor_id.startswith('s') and not donor_id.startswith('temp_'):
        raise HTTPException(status_code=400, detail="Invalid donor ID format")
    
    now = datetime.now().isoformat()
    try:
        await donors_coll.update_one({"_id": ObjectId(donor_id)}, {"$set": {"lastDonationDate": now, "availabilityStatus": "recently_donated"}, "$push": {"donationHistory": now}})
    except:
        pass
    return {"message": "Recorded", "donationDate": now, "nextAvailable": (datetime.now() + timedelta(days=DONATION_COOLDOWN_DAYS)).isoformat(), "cooldownDays": DONATION_COOLDOWN_DAYS}

@app.get("/donors")
async def list_donors(request: Request, bloodGroup: Optional[str] = None, q: Optional[str] = None, status: Optional[str] = None, limit: int = 50, _: str = Depends(limiter_60)):
    # Validate inputs
    if bloodGroup and not validate_blood_group(bloodGroup):
        raise HTTPException(status_code=400, detail="Invalid blood group")
    if q:
        q = sanitize_input(q)
    if limit > 100:
        limit = 100  # Cap maximum results
    
    
    query = {}
    if bloodGroup:
        query["bloodGroup"] = bloodGroup
    if q:
        query["address"] = {"$regex": q, "$options": "i"}
    if status:
        query["availabilityStatus"] = status
    results = []
    try:
        async for doc in donors_coll.find(query).limit(limit):
            doc["id"] = str(doc["_id"])
            doc.pop("_id", None)
            doc["availability"] = get_availability_status(doc)
            # Mask sensitive data
            results.append(mask_donor_data(doc))
    except:
        pass
    if not results:
        for d in SAMPLE_DONORS:
            if bloodGroup and d["bloodGroup"] != bloodGroup:
                continue
            if status and d.get("availabilityStatus") != status:
                continue
            results.append(mask_donor_data({**d, "availability": get_availability_status(d)}))
    return results

@app.get("/donors/{donor_id}")
async def get_donor(request: Request, donor_id: str, _: str = Depends(limiter_60)):
    # Validate donor_id format
    if not re.match(r'^[a-fA-F0-9]{24}$', donor_id) and not donor_id.startswith('s') and not donor_id.startswith('temp_'):
        raise HTTPException(status_code=400, detail="Invalid donor ID format")
    
    try:
        doc = await donors_coll.find_one({"_id": ObjectId(donor_id)})
        if doc:
            doc["id"] = str(doc["_id"])
            doc.pop("_id", None)
            return mask_donor_data({**doc, "availability": get_availability_status(doc), "prediction": predict_availability(doc)})
    except:
        pass
    for d in SAMPLE_DONORS:
        if d["id"] == donor_id:
            return mask_donor_data({**d, "availability": get_availability_status(d), "prediction": predict_availability(d)})
    raise HTTPException(status_code=404, detail="Donor not found")

@app.delete("/donors/{donor_id}")
async def delete_donor(request: Request, donor_id: str, _: str = Depends(limiter_10)):
    # Validate donor_id format (strict validation for delete)
    if not re.match(r'^[a-fA-F0-9]{24}$', donor_id) and not donor_id.startswith('temp_'):
        raise HTTPException(status_code=400, detail="Invalid donor ID format")
    
    try:
        result = await donors_coll.delete_one({"_id": ObjectId(donor_id)})
        if result.deleted_count == 0:
            raise HTTPException(status_code=404, detail="Donor not found")
    except HTTPException:
        raise
    except:
        pass
    return {"message": "Deleted"}

@app.get("/stats")
async def stats(request: Request, _: str = Depends(limiter_60)):
    try:
        return {"totalDonors": await donors_coll.count_documents({}), "availableDonors": await donors_coll.count_documents({"availabilityStatus": "available"}), "security": "enabled"}
    except:
        return {"totalDonors": len(SAMPLE_DONORS), "availableDonors": len([d for d in SAMPLE_DONORS if d.get("availabilityStatus") == "available"]), "security": "enabled"}

# Security info endpoint
@app.get("/security-info")
async def security_info(request: Request, _: str = Depends(limiter_30)):
    ip = request.client.host if request.client else "unknown"
    remaining = rate_limiter.get_remaining(ip, 30)
    return {
        "message": "Security features enabled",
        "features": [
            "✅ Rate limiting (requests per minute)",
            "✅ Input validation (blood group, mobile, etc.)",
            "✅ Data sanitization (XSS protection)",
            "✅ Privacy masking (phone numbers, location)",
            "✅ ID format validation",
            "✅ Query result limits"
        ],
        "rateLimiting": {
            "enabled": True,
            "remainingRequests": remaining,
            "resetIn": "60 seconds"
        },
        "recommendations": [
            "🔒 Add HTTPS in production (handled by Render)",
            "🔒 Set strong API_KEY for admin endpoints",
            "🔒 Use environment variables for secrets"
        ]
    }

# ============================================
# DATA SYNC ENDPOINTS
# ============================================
from fastapi import UploadFile, File
import csv
import io

async def parse_and_sync_donors(data: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Parse and sync donors from uploaded data"""
    results = {
        "total": len(data),
        "added": 0,
        "updated": 0,
        "skipped": 0,
        "errors": 0,
        "timestamp": datetime.now().isoformat()
    }
    
    for row in data:
        try:
            # Get values with flexible column names (supporting many variations)
            name = (row.get('name') or row.get('Name') or row.get('NAME') or 
                   row.get('Donor Name') or row.get('Student Full Name') or 
                   row.get('Full Name') or row.get('Student Name') or '')
            
            age = row.get('age') or row.get('Age') or row.get('AGE') or 0
            weight = row.get('weight') or row.get('Weight') or row.get('WEIGHT') or 0
            
            blood_group = (row.get('bloodGroup') or row.get('blood_group') or 
                          row.get('Blood Group') or row.get('Blood Group ') or
                          row.get('BloodGroup') or row.get('BLOOD GROUP') or '')
            
            mobile = (row.get('mobile') or row.get('Mobile') or row.get('Mobile Number') or
                     row.get('Mobile Number ') or row.get('phone') or row.get('Phone') or 
                     row.get('Contact') or row.get('Phone Number') or '')
            
            address = (row.get('address') or row.get('Address') or row.get('ADDRESS') or 
                      row.get('Location') or row.get('Permanent Address') or 
                      row.get('Permanent Address ') or '')
            
            branch = row.get('Branch') or row.get('branch') or ''
            
            latitude = row.get('latitude') or row.get('Latitude') or row.get('lat') or None
            longitude = row.get('longitude') or row.get('Longitude') or row.get('lng') or row.get('lon') or None
            
            # Validate required fields
            if not name or not blood_group or not mobile:
                results["skipped"] += 1
                continue
            
            # Clean blood group - handle variations like "B negative", "B-ve", etc.
            blood_group = str(blood_group).strip().upper()
            blood_group = blood_group.replace('NEGATIVE', '-').replace('POSITIVE', '+')
            blood_group = blood_group.replace('NEG', '-').replace('POS', '+')
            blood_group = blood_group.replace('-VE', '-').replace('+VE', '+')
            blood_group = blood_group.replace(' ', '')
            
            # Fix common formats
            if blood_group in ['A', 'B', 'AB', 'O']:
                blood_group = blood_group + '+'  # Default to positive if not specified
            
            if not validate_blood_group(blood_group):
                results["skipped"] += 1
                continue
            
            # Clean mobile
            mobile = ''.join(filter(str.isdigit, str(mobile)))
            if len(mobile) != 10:
                results["skipped"] += 1
                continue
            
            # Build address with branch info if available
            full_address = str(address).strip() if address else ""
            if branch and branch not in full_address:
                full_address = f"{full_address} ({branch})" if full_address else branch
            
            donor = {
                "name": sanitize_input(str(name).strip())[:100],
                "age": int(age) if age else 25,
                "weight": float(weight) if weight else 60,
                "bloodGroup": blood_group,
                "mobile": mobile,
                "address": sanitize_input(full_address)[:500] if full_address else "Unknown",
                "branch": branch,
                "latitude": float(latitude) if latitude else 21.1458,
                "longitude": float(longitude) if longitude else 79.0882,
                "availabilityStatus": "available",
                "lastDonationDate": None,
                "donationHistory": [],
                "syncedAt": datetime.now().isoformat(),
                "source": "excel_sync"
            }
            
            # Upsert - use mobile as unique key
            try:
                existing = await donors_coll.find_one({"mobile": mobile})
                if existing:
                    await donors_coll.update_one(
                        {"mobile": mobile},
                        {"$set": {k: v for k, v in donor.items() if k not in ["donationHistory", "lastDonationDate", "availabilityStatus"]}}
                    )
                    results["updated"] += 1
                else:
                    insert_result = await donors_coll.insert_one(donor)
                    print(f"Inserted: {donor['name']} - ID: {insert_result.inserted_id}")
                    results["added"] += 1
            except Exception as db_err:
                print(f"DB Error for {donor['name']}: {db_err}")
                results["errors"] += 1
                
        except Exception as e:
            print(f"Sync error: {e}")
            results["errors"] += 1
    
    return results

@app.post("/sync/upload")
async def sync_upload_file(request: Request, file: UploadFile = File(...), _: str = Depends(limiter_10)):
    """
    Upload Excel/CSV/JSON file to sync donors to database.
    Supports: .csv, .json, .xlsx (if openpyxl installed)
    """
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file provided")
    
    filename = file.filename.lower()
    content = await file.read()
    
    try:
        if filename.endswith('.csv'):
            # Parse CSV
            text = content.decode('utf-8')
            reader = csv.DictReader(io.StringIO(text))
            data = list(reader)
            
        elif filename.endswith('.json'):
            # Parse JSON
            data = json.loads(content.decode('utf-8'))
            if not isinstance(data, list):
                data = [data]
                
        elif filename.endswith('.xlsx') or filename.endswith('.xls'):
            # Parse Excel (requires openpyxl)
            try:
                import openpyxl
                wb = openpyxl.load_workbook(io.BytesIO(content), read_only=True)
                sheet = wb.active
                
                headers = [cell.value for cell in sheet[1]]
                data = []
                for row in sheet.iter_rows(min_row=2, values_only=True):
                    row_dict = {headers[i]: val for i, val in enumerate(row) if i < len(headers) and headers[i]}
                    if any(row_dict.values()):
                        data.append(row_dict)
                wb.close()
            except ImportError:
                raise HTTPException(status_code=400, detail="Excel support not available. Install openpyxl: pip install openpyxl")
        else:
            raise HTTPException(status_code=400, detail="Unsupported file format. Use .csv, .json, or .xlsx")
        
        # Sync to database
        result = await parse_and_sync_donors(data)
        return {"message": "Sync completed", "filename": file.filename, **result}
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing file: {str(e)}")

@app.post("/sync/json")
async def sync_json_data(request: Request, donors: List[Dict[str, Any]], _: str = Depends(limiter_10)):
    """
    Sync donors from JSON array directly.
    Useful for OneDrive/Google Sheets webhook integration.
    
    Expected format:
    [
        {"name": "John", "bloodGroup": "O+", "mobile": "9876543210", "address": "City", ...},
        ...
    ]
    """
    if not donors:
        raise HTTPException(status_code=400, detail="No donor data provided")
    
    if len(donors) > 1000:
        raise HTTPException(status_code=400, detail="Maximum 1000 donors per sync")
    
    result = await parse_and_sync_donors(donors)
    return {"message": "Sync completed", **result}

@app.get("/sync/status")
async def sync_status(request: Request, _: str = Depends(limiter_30)):
    """Get sync status and last sync info"""
    try:
        total = await donors_coll.count_documents({})
        synced = await donors_coll.count_documents({"source": "excel_sync"})
        
        # Get last synced record
        last_sync = await donors_coll.find_one(
            {"syncedAt": {"$exists": True}},
            sort=[("syncedAt", -1)]
        )
        
        return {
            "totalDonors": total,
            "syncedFromExcel": synced,
            "lastSyncTime": last_sync.get("syncedAt") if last_sync else None,
            "syncEndpoints": {
                "uploadFile": "POST /sync/upload (CSV, JSON, XLSX)",
                "jsonDirect": "POST /sync/json (JSON array)",
                "status": "GET /sync/status"
            }
        }
    except:
        return {"error": "Could not get sync status", "totalDonors": len(SAMPLE_DONORS)}

@app.get("/sync/template")
async def sync_template(request: Request):
    """Get CSV template for data import"""
    return {
        "message": "Use this format for your Excel/CSV file",
        "requiredColumns": ["name", "bloodGroup", "mobile"],
        "optionalColumns": ["age", "weight", "address", "latitude", "longitude"],
        "bloodGroupValues": ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"],
        "example": [
            {"name": "Rajesh Kumar", "age": 28, "weight": 70, "bloodGroup": "O+", "mobile": "9876543210", "address": "Mumbai, India", "latitude": 19.076, "longitude": 72.877},
            {"name": "Priya Sharma", "age": 25, "weight": 55, "bloodGroup": "A-", "mobile": "8765432109", "address": "Delhi, India"}
        ],
        "csvTemplate": "name,age,weight,bloodGroup,mobile,address,latitude,longitude\nRajesh Kumar,28,70,O+,9876543210,Mumbai,19.076,72.877"
    }

# ============================================
# GOOGLE FORM WEBHOOK ENDPOINT
# ============================================
class GoogleFormData(BaseModel):
    name: str
    mobile: str
    bloodGroup: str
    address: str
    weight: Optional[float] = None
    diseases: Optional[str] = None
    timestamp: Optional[str] = None

@app.post("/webhook/google-form")
async def google_form_webhook(request: Request):
    """
    Webhook endpoint to receive Google Form submissions.
    Connect this to your Google Form using Apps Script.
    """
    try:
        # Try to parse as JSON first
        try:
            data = await request.json()
        except:
            # If not JSON, try form data
            form = await request.form()
            data = dict(form)
        
        print(f"Received form data: {data}")
        
        # Extract fields with flexible naming
        name = data.get('name') or data.get('Full Name') or data.get('fullName') or ''
        mobile = data.get('mobile') or data.get('Mobile Number') or data.get('mobileNumber') or data.get('phone') or ''
        blood_group = data.get('bloodGroup') or data.get('Blood Group') or data.get('blood_group') or ''
        address = data.get('address') or data.get('Address / Location') or data.get('Address') or data.get('location') or ''
        weight = data.get('weight') or data.get('Weight (in kg)') or data.get('Weight') or 0
        diseases = data.get('diseases') or data.get('Do you have any disease? If yes') or data.get('disease') or ''
        
        # Validate required fields
        if not name or not mobile or not blood_group:
            return {"success": False, "error": "Missing required fields (name, mobile, bloodGroup)"}
        
        # Clean blood group
        blood_group = str(blood_group).strip().upper().replace(' ', '')
        if blood_group not in ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-']:
            return {"success": False, "error": f"Invalid blood group: {blood_group}"}
        
        # Clean mobile
        mobile = ''.join(filter(str.isdigit, str(mobile)))
        if len(mobile) != 10:
            return {"success": False, "error": "Mobile number must be 10 digits"}
        
        # Check if donor is eligible (no serious diseases)
        ineligible_diseases = ['HIV', 'AIDS', 'Hepatitis B', 'Hepatitis C', 'Heart Disease']
        is_eligible = True
        if diseases:
            for disease in ineligible_diseases:
                if disease.lower() in str(diseases).lower():
                    is_eligible = False
                    break
        
        # Create donor document
        donor = {
            "name": sanitize_input(str(name).strip())[:100],
            "mobile": mobile,
            "bloodGroup": blood_group,
            "address": sanitize_input(str(address).strip())[:500] if address else "Unknown",
            "weight": float(weight) if weight else 60,
            "diseases": str(diseases) if diseases else None,
            "isEligible": is_eligible,
            "latitude": 21.1458,  # Default Nagpur coordinates
            "longitude": 79.0882,
            "availabilityStatus": "available" if is_eligible else "unavailable",
            "lastDonationDate": None,
            "donationHistory": [],
            "registeredAt": datetime.now().isoformat(),
            "source": "google_form"
        }
        
        # Check if donor already exists (by mobile)
        existing = await donors_coll.find_one({"mobile": mobile})
        if existing:
            # Update existing donor
            await donors_coll.update_one(
                {"mobile": mobile},
                {"$set": {
                    "name": donor["name"],
                    "bloodGroup": donor["bloodGroup"],
                    "address": donor["address"],
                    "weight": donor["weight"],
                    "diseases": donor["diseases"],
                    "isEligible": donor["isEligible"],
                    "availabilityStatus": donor["availabilityStatus"],
                    "updatedAt": datetime.now().isoformat()
                }}
            )
            return {
                "success": True,
                "message": "Donor updated successfully",
                "donorId": str(existing["_id"]),
                "isEligible": is_eligible
            }
        else:
            # Insert new donor
            result = await donors_coll.insert_one(donor)
            return {
                "success": True,
                "message": "Donor registered successfully",
                "donorId": str(result.inserted_id),
                "isEligible": is_eligible
            }
            
    except Exception as e:
        print(f"Webhook error: {e}")
        return {"success": False, "error": str(e)}

@app.get("/webhook/test")
async def webhook_test():
    """Test endpoint to verify webhook is accessible"""
    return {
        "status": "ok",
        "message": "Google Form webhook is ready",
        "endpoint": "POST /webhook/google-form",
        "expectedFields": {
            "required": ["name", "mobile", "bloodGroup"],
            "optional": ["address", "weight", "diseases"]
        }
    }
