# BloodBuddy FastAPI Backend

This is a minimal FastAPI backend tailored to the provided React frontend.
It stores donor records in MongoDB and exposes a simple API.

What this provides

- POST /         -> used by the current frontend (it posts to root)
- POST /donors   -> RESTful donor registration
- GET /donors    -> list donors (filter by `bloodGroup` or `q` for address search)
- GET /donors/{id} -> get a donor by id
- DELETE /donors/{id} -> delete a donor

Quick start

1. Create a virtual environment and install:

   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt

2. Create `.env` from the example and set your MongoDB URI:

   cp .env.example .env
   # Edit .env and set MONGODB_URI if needed

3. Run the server (default port 8000):

   uvicorn main:app --reload --port 8000

Notes about the frontend

- The React app currently posts to `http://localhost:3000` (root). The backend defaults to port 8000.
  Update the frontend fetch target to `http://localhost:8000` (or start uvicorn with `--port 3000` and ensure React dev server is not using it).

Example curl

Create donor (POST /):

curl -X POST http://localhost:8000/ -H "Content-Type: application/json" -d '{"name":"John Doe","age":30,"weight":70,"bloodGroup":"A+","mobile":"1234567890","whatsapp":"1234567890","address":"Nagpur, MH, India"}'

List donors (GET /donors):

curl "http://localhost:8000/donors?bloodGroup=A+&limit=10"

