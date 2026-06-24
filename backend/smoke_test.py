"""End-to-end smoke test for the Muscle Bros API.

Run with the backend live on :8001:
    ./.venv/Scripts/python.exe smoke_test.py
"""
import sys
import time
import uuid

import httpx

BASE = "http://127.0.0.1:8001"
client = httpx.Client(base_url=BASE, timeout=30.0)

passed = 0
failed = 0
fails: list[str] = []


def check(name: str, cond: bool, extra: str = ""):
    global passed, failed
    if cond:
        passed += 1
        print(f"  PASS  {name}")
    else:
        failed += 1
        fails.append(name)
        print(f"  FAIL  {name}  {extra}")


print("=" * 60)
print("MUSCLE BROS API — SMOKE TEST")
print("=" * 60)

# ---- health & public ----
print("\n[ Health & Public ]")
r = client.get("/health")
check("GET /health 200", r.status_code == 200, str(r.status_code))
hd = r.json()
check("health: redis", hd.get("redis") is True)
check("health: smtp_configured", hd.get("smtp_configured") is True)
check("health: groq_configured", hd.get("groq_configured") is True)

r = client.get("/plans/")
check("GET /plans/ 200", r.status_code == 200)
plans = r.json()
check("plans seeded (3)", len(plans) == 3, str(len(plans)))
plan_id = plans[0]["id"] if plans else None

r = client.get("/blog/")
check("GET /blog/ 200", r.status_code == 200)
check("blog seeded (>=4)", len(r.json()) >= 4)

# ---- chatbot / Groq ----
print("\n[ Chatbot (Groq) ]")
r = client.get("/chatbot/status")
check("GET /chatbot/status ready", r.status_code == 200 and r.json().get("ready") is True)
r = client.post("/chatbot/", json={"messages": [{"role": "user", "content": "How do I join Muscle Bros?"}]})
check("POST /chatbot/ 200", r.status_code == 200, str(r.status_code))
check("chatbot returns reply text", bool(r.json().get("reply")))
# escalation
r = client.post("/chatbot/", json={"messages": [{"role": "user", "content": "I want to speak to a human please"}]})
check("chatbot escalation action", r.json().get("action") == "escalate_to_contact_form", str(r.json().get("action")))

# ---- auth / user flow ----
print("\n[ Auth & User Flow ]")
email = f"test_{uuid.uuid4().hex[:8]}@example.com"
pwd = "Passw0rd!"
r = client.post("/auth/register", json={"name": "Test Bro", "email": email, "password": pwd})
check("POST /auth/register 201", r.status_code == 201, str(r.status_code))
tok = r.json().get("access_token")
refresh = r.json().get("refresh_token")
check("register returns access+refresh", bool(tok) and bool(refresh))
H = {"Authorization": f"Bearer {tok}"}

r = client.post("/auth/register", json={"name": "Dup", "email": email, "password": pwd})
check("duplicate register 409", r.status_code == 409, str(r.status_code))

r = client.post("/auth/login", json={"email": email, "password": pwd})
check("POST /auth/login 200", r.status_code == 200)
tok = r.json()["access_token"]
H = {"Authorization": f"Bearer {tok}"}

r = client.post("/auth/login", json={"email": email, "password": "wrong"})
check("login wrong password 401", r.status_code == 401)

r = client.get("/auth/me", headers=H)
check("GET /auth/me 200", r.status_code == 200 and r.json()["email"] == email)

r = client.post("/auth/refresh", json={"refresh_token": refresh})
check("POST /auth/refresh 200", r.status_code == 200 and bool(r.json().get("access_token")))

# ---- subscription flow ----
print("\n[ Subscription Flow ]")
r = client.post("/subscriptions/", json={"plan_id": plan_id}, headers=H)
check("POST /subscriptions/ 201", r.status_code == 201, str(r.status_code))
sub = r.json()
check("subscription active", sub.get("status") == "active")
old_expiry = sub.get("expires_at")

r = client.get("/subscriptions/me", headers=H)
check("GET /subscriptions/me 200", r.status_code == 200 and r.json() is not None)

r = client.post("/subscriptions/me/extend", json={"plan_id": plan_id}, headers=H)
check("POST /subscriptions/me/extend 200", r.status_code == 200)
check("extend pushes expiry out", r.json().get("expires_at") > old_expiry)

# ---- change password (self) ----
print("\n[ Change Password ]")
r = client.post("/users/me/change-password", json={"current_password": pwd, "new_password": "NewPass1!"}, headers=H)
check("POST /users/me/change-password 200", r.status_code == 200, str(r.status_code))
r = client.post("/auth/login", json={"email": email, "password": "NewPass1!"})
check("login with new password", r.status_code == 200)
tok = r.json()["access_token"]
H = {"Authorization": f"Bearer {tok}"}

# cancel
r = client.delete("/subscriptions/me", headers=H)
check("DELETE /subscriptions/me 200", r.status_code == 200, str(r.status_code))

# ---- messages (public submit) ----
print("\n[ Messages ]")
r = client.post("/messages/", json={"name": "Visitor", "email": "v@example.com", "message": "Test message", "is_from_chatbot": False})
check("POST /messages/ 201", r.status_code == 201)
msg_id = r.json()["id"]

# ---- security: admin endpoints blocked for normal user ----
print("\n[ Authorization Guards ]")
r = client.get("/admin/stats", headers=H)
check("user blocked from /admin/stats 403", r.status_code == 403, str(r.status_code))
r = client.get("/admin/stats")
check("anon blocked from /admin/stats 401", r.status_code == 401, str(r.status_code))
r = client.get("/users/")
check("anon blocked from /users/ 401", r.status_code == 401)

# ---- admin flow ----
print("\n[ Admin Flow ]")
r = client.post("/auth/login", json={"email": "abdullah2w1w@gmail.com", "password": "Admin@123"})
check("admin login 200", r.status_code == 200, str(r.status_code))
atok = r.json()["access_token"]
check("admin role is admin", r.json()["user"]["role"] == "admin")
AH = {"Authorization": f"Bearer {atok}"}

r = client.get("/admin/stats", headers=AH)
check("GET /admin/stats 200", r.status_code == 200)
check("stats has total_users", "total_users" in r.json())

r = client.get("/admin/recent-subscriptions", headers=AH)
check("GET /admin/recent-subscriptions 200", r.status_code == 200)

r = client.get("/subscriptions/", headers=AH)
check("GET /subscriptions/ (admin) 200", r.status_code == 200)

r = client.get("/subscriptions/", params={"status": "active"}, headers=AH)
check("GET /subscriptions/?status=active 200", r.status_code == 200)

r = client.get("/users/", headers=AH)
check("GET /users/ (admin) 200", r.status_code == 200)

# admin create user
nu_email = f"admincreated_{uuid.uuid4().hex[:6]}@example.com"
r = client.post("/users/", json={"name": "Made By Admin", "email": nu_email, "password": "Temp123!", "role": "user"}, headers=AH)
check("POST /users/ (admin create) 201", r.status_code == 201, str(r.status_code))
nu_id = r.json()["id"]

r = client.patch(f"/users/{nu_id}", json={"is_active": False}, headers=AH)
check("PATCH /users/{id} (deactivate) 200", r.status_code == 200 and r.json()["is_active"] is False)

r = client.patch(f"/users/{nu_id}", json={"role": "admin"}, headers=AH)
check("PATCH /users/{id} (promote) 200", r.status_code == 200 and r.json()["role"] == "admin")

r = client.post(f"/users/{nu_id}/reset-password", json={"new_password": "Reset123!"}, headers=AH)
check("POST /users/{id}/reset-password 200", r.status_code == 200)

r = client.get(f"/users/{nu_id}/subscriptions", headers=AH)
check("GET /users/{id}/subscriptions 200", r.status_code == 200)

r = client.delete(f"/users/{nu_id}", headers=AH)
check("DELETE /users/{id} 204", r.status_code == 204, str(r.status_code))

# messages admin
r = client.get("/messages/", headers=AH)
check("GET /messages/ (admin) 200", r.status_code == 200 and len(r.json()) >= 1)
r = client.patch(f"/messages/{msg_id}/read", headers=AH)
check("PATCH /messages/{id}/read 200", r.status_code == 200 and r.json()["is_read"] is True)
r = client.post(f"/messages/{msg_id}/reply", json={"admin_reply": "Thanks for reaching out!"}, headers=AH)
check("POST /messages/{id}/reply 200 (sends email in bg)", r.status_code == 200)

# plans admin CRUD
print("\n[ Plans & Blog CRUD ]")
r = client.post("/plans/", json={"name": "TestPlan", "description": "x", "price_gbp": 5, "duration_days": 7, "features": ["a"]}, headers=AH)
check("POST /plans/ 201", r.status_code == 201)
tp_id = r.json()["id"]
r = client.patch(f"/plans/{tp_id}", json={"price_gbp": 6}, headers=AH)
check("PATCH /plans/{id} 200", r.status_code == 200 and float(r.json()["price_gbp"]) == 6)
r = client.delete(f"/plans/{tp_id}", headers=AH)
check("DELETE /plans/{id} 204", r.status_code == 204)

# blog admin CRUD
r = client.post("/blog/", json={"title": "Smoke Test Post", "excerpt": "e", "content": "Body here", "tags": ["test"]}, headers=AH)
check("POST /blog/ 201", r.status_code == 201, str(r.status_code))
bp = r.json()
bslug = bp["slug"]
r = client.get(f"/blog/{bslug}")
check("GET /blog/{slug} 200", r.status_code == 200)
r = client.patch(f"/blog/{bp['id']}", json={"title": "Updated Title"}, headers=AH)
check("PATCH /blog/{id} 200", r.status_code == 200 and r.json()["title"] == "Updated Title")
r = client.get("/blog/admin/all", headers=AH)
check("GET /blog/admin/all 200", r.status_code == 200)
r = client.delete(f"/blog/{bp['id']}", headers=AH)
check("DELETE /blog/{id} 204", r.status_code == 204)

# logout
r = client.post("/auth/logout", json={"refresh_token": refresh})
check("POST /auth/logout 200", r.status_code == 200)

print("\n" + "=" * 60)
print(f"RESULTS: {passed} passed, {failed} failed")
if fails:
    print("FAILED:", ", ".join(fails))
print("=" * 60)
sys.exit(1 if failed else 0)
