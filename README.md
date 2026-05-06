# 🩸 LifeLink — Blood & Organ Donation Management System

A fully working donation management system built with Python Flask + SQLite + vanilla HTML/CSS/JS.

---

## 📁 Project Structure

```
donation-system/
├── backend/
│   ├── app.py              ← Flask server + all REST APIs
│   └── requirements.txt    ← Python dependencies
├── frontend/
│   ├── index.html          ← Dashboard (stats, donors, inventory, requests)
│   ├── register.html       ← User registration (donor/recipient/admin)
│   ├── inventory.html      ← Blood inventory management
│   └── request.html        ← Create requests + matching system
└── database/
    └── donation.db         ← Auto-created SQLite database on first run
```

---

## ⚙️ Setup & Running

### Step 1 — Install Python dependencies

```bash
cd backend
pip install flask flask-cors
```

> Python 3.8+ required. If using system Python on newer Linux:
> `pip install flask flask-cors --break-system-packages`

---

### Step 2 — Start the backend server

```bash
cd backend
python app.py
```

You should see:
```
✅ Database initialised at: .../database/donation.db
🚀 Server running at http://127.0.0.1:5000
 * Running on http://127.0.0.1:5000
```

The database is **auto-created** with sample data on first run. No manual setup needed.

---

### Step 3 — Open the frontend

Open any of these files directly in your browser (double-click or drag into browser):

| File | Description |
|------|-------------|
| `frontend/index.html` | Dashboard with live stats |
| `frontend/register.html` | Register donors & recipients |
| `frontend/inventory.html` | View & add blood stock |
| `frontend/request.html` | Create requests + find matches |

> **Important:** The Flask server must be running on port 5000 for the frontend to work.

---

## 🔌 REST API Reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Server health check |
| GET | `/stats` | Dashboard statistics |
| POST | `/register` | Register a new user |
| GET | `/users` | List all users (filter: `?role=donor&blood_group=O+`) |
| POST | `/add-blood` | Add blood inventory |
| GET | `/inventory` | Full inventory with facility info |
| GET | `/inventory/summary` | Total units per blood group |
| POST | `/request` | Create blood or organ request |
| GET | `/requests` | List all requests |
| GET | `/match/<id>` | Find compatible donors for a request |
| GET | `/facilities` | List blood bank facilities |

---

## 🧪 Test APIs with curl

```bash
# Health check
curl http://127.0.0.1:5000/health

# Get all stats
curl http://127.0.0.1:5000/stats

# Register a donor
curl -X POST http://127.0.0.1:5000/register \
  -H "Content-Type: application/json" \
  -d '{"name":"Amit Sharma","email":"amit@test.com","role":"donor","blood_group":"O+","city":"Mumbai","age":29}'

# Add blood inventory
curl -X POST http://127.0.0.1:5000/add-blood \
  -H "Content-Type: application/json" \
  -d '{"blood_group":"O+","units":10,"facility_id":1,"expiry_date":"2025-09-15"}'

# Create a blood request
curl -X POST http://127.0.0.1:5000/request \
  -H "Content-Type: application/json" \
  -d '{"recipient_id":6,"request_type":"blood","blood_group":"A+","units_needed":2,"urgency":"urgent"}'

# Create an organ request
curl -X POST http://127.0.0.1:5000/request \
  -H "Content-Type: application/json" \
  -d '{"recipient_id":7,"request_type":"organ","organ_type":"Kidney","urgency":"critical"}'

# Find matches for request ID 1
curl http://127.0.0.1:5000/match/1

# Filter donors by blood group
curl "http://127.0.0.1:5000/users?role=donor&blood_group=O%2B"
```

---

## 🩸 Blood Compatibility Logic

Implemented in backend (`app.py`):

| Recipient | Compatible Donors |
|-----------|-------------------|
| A+  | A+, A-, O+, O- |
| A-  | A-, O- |
| B+  | B+, B-, O+, O- |
| B-  | B-, O- |
| AB+ | All types (Universal Recipient) |
| AB- | A-, B-, AB-, O- |
| O+  | O+, O- |
| O-  | O- only |

---

## 🗄️ Database Schema

```sql
Users           — id, name, email, phone, role, blood_group, city, age, is_available
Facilities      — id, name, city, phone, email
Blood_Inventory — id, facility_id(FK), blood_group, units, expiry_date
Organ_Pledges   — id, donor_id(FK), organ_type, status
Requests        — id, recipient_id(FK), request_type, blood_group, organ_type, units_needed, urgency, status, notes
```

---

## 📊 Sample Data Included

- **8 Users**: 5 donors, 2 recipients, 1 admin across Mumbai, Delhi, Bengaluru
- **3 Facilities**: City Blood Bank, LifeSaver Hospital, Apollo Donation Hub
- **7 Blood Inventory entries**: 81 total units across all blood types
- **4 Organ Pledges**: Kidney, Liver, Eye, Heart
- **3 Sample Requests**: 2 blood (A+, B-), 1 organ (Kidney)

---

## ❓ Troubleshooting

| Problem | Fix |
|---------|-----|
| `ModuleNotFoundError: flask` | Run `pip install flask flask-cors` |
| Frontend shows "Backend offline" | Make sure `python app.py` is running |
| Port 5000 already in use | `lsof -ti:5000 \| xargs kill` then restart |
| Database errors | Delete `database/donation.db` and restart server |
| CORS errors in browser | Already handled via `flask-cors` — ensure server is on port 5000 |
