"""OpsDesk REST API and static single-page application."""
import logging
import re
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
import jwt
from fastapi import FastAPI, Depends, HTTPException, Query, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator
from .db import db, initialize
from .security import hash_password, verify_password, issue_token, read_token

log = logging.getLogger("opsdesk")
@asynccontextmanager
async def lifespan(app):
    initialize()
    yield

app = FastAPI(title="OpsDesk API", version="1.0.0", lifespan=lifespan)
bearer = HTTPBearer(auto_error=False)
Status = Literal["Open", "In progress", "Resolved"]
Priority = Literal["Low", "Medium", "High", "Urgent"]
Category = Literal["Technical", "Access", "Infrastructure", "Other"]

def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
def uid():
    return str(uuid.uuid4())

class Login(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)
    @field_validator("email")
    @classmethod
    def normalize(cls, value):
        value = value.strip().lower()
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("Enter a valid email address.")
        return value

class Register(Login):
    name: str = Field(min_length=2, max_length=80)
    password: str = Field(min_length=10, max_length=128)
    @field_validator("name")
    @classmethod
    def clean_name(cls, value):
        if len(value.strip()) < 2:
            raise ValueError("Enter a name.")
        return value.strip()

class TicketCreate(BaseModel):
    title: str = Field(min_length=4, max_length=150)
    description: str = Field(min_length=8, max_length=4000)
    category: Category
    priority: Priority = "Medium"
    @field_validator("title", "description")
    @classmethod
    def clean(cls, value):
        value = value.strip()
        if len(value) < 4:
            raise ValueError("Enter meaningful text.")
        return value

class TicketUpdate(BaseModel):
    status: Status | None = None
    assignee_id: str | None = Field(default=None, max_length=36)

class Comment(BaseModel):
    body: str = Field(min_length=1, max_length=2000)
    @field_validator("body")
    @classmethod
    def clean(cls, value):
        if not value.strip():
            raise ValueError("Enter a comment.")
        return value.strip()

def fail(code, message):
    raise HTTPException(code, message)

def public_user(u):
    return {k: u[k] for k in ("id", "name", "email", "role")}

def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
    if not credentials:
        fail(401, "Sign in required.")
    try:
        user_id = read_token(credentials.credentials)
    except jwt.InvalidTokenError:
        fail(401, "Session expired or invalid. Sign in again.")
    with db() as d:
        user = d.one("SELECT id, name, email, role FROM users WHERE id=?", (user_id,))
    if not user:
        fail(401, "Unknown account.")
    return user

def scope(user):
    if user["role"] == "admin":
        return "1=1", []
    return "(t.reporter_id=? OR t.assignee_id=?)", [user["id"], user["id"]]

TICKET_SELECT = """SELECT t.*, r.name AS reporter_name, a.name AS assignee_name
FROM tickets t JOIN users r ON r.id=t.reporter_id
LEFT JOIN users a ON a.id=t.assignee_id"""

def visible_ticket(d, user, ticket_id):
    where, params = scope(user)
    item = d.one(TICKET_SELECT + " WHERE t.id=? AND " + where, [ticket_id, *params])
    if not item:
        fail(404, "Ticket not found.")
    return item

@app.middleware("http")
async def secure_headers(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    elapsed = (time.perf_counter() - start) * 1000
    response.headers["X-Response-Time-Ms"] = f"{elapsed:.2f}"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    # Swagger uses external assets; app pages use a restrictive CSP.
    if request.url.path not in ("/docs", "/redoc"):
        response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
        log.info("%s %s %s %.2fms", request.method, request.url.path, response.status_code, elapsed)
    return response

@app.get("/api/health")
def health():
    with db() as d:
        d.one("SELECT 1 AS ok")
    return {"status": "ok"}

@app.post("/api/auth/register", status_code=201)
def register(data: Register):
    user = {"id": uid(), "name": data.name, "email": data.email, "role": "member"}
    password_hash = hash_password(data.password)
    with db() as d:
        # ON CONFLICT is portable and avoids an account-creation race.
        result = d.execute("INSERT INTO users(id,name,email,password_hash,role) VALUES(?,?,?,?,?) ON CONFLICT(email) DO NOTHING",
                          (user["id"], user["name"], user["email"], password_hash, user["role"]))
        if result.rowcount != 1:
            fail(409, "Account already exists.")
    return {"token": issue_token(user["id"]), "user": user}

@app.post("/api/auth/login")
def login(data: Login):
    with db() as d:
        user = d.one("SELECT * FROM users WHERE email=?", (data.email,))
    if not user or not verify_password(data.password, user["password_hash"]):
        fail(401, "Invalid email or password.")
    return {"token": issue_token(user["id"]), "user": public_user(user)}

@app.get("/api/me")
def me(user=Depends(current_user)):
    return user

@app.get("/api/users")
def users(user=Depends(current_user)):
    if user["role"] != "admin":
        fail(403, "Administrator access required.")
    with db() as d:
        return d.all("SELECT id,name,role FROM users ORDER BY name")

@app.get("/api/summary")
def summary(user=Depends(current_user)):
    where, params = scope(user)
    with db() as d:
        result = d.one("""SELECT COUNT(*) AS total,
        COALESCE(SUM(CASE WHEN status='Open' THEN 1 ELSE 0 END),0) AS open,
        COALESCE(SUM(CASE WHEN status='In progress' THEN 1 ELSE 0 END),0) AS in_progress,
        COALESCE(SUM(CASE WHEN status='Resolved' THEN 1 ELSE 0 END),0) AS resolved,
        COALESCE(SUM(CASE WHEN status!='Resolved' AND priority='Urgent' THEN 1 ELSE 0 END),0) AS urgent
        FROM tickets t WHERE """ + where, params)
    return result

@app.get("/api/tickets")
def list_tickets(status: Status | None = None, priority: Priority | None = None,
                 q: str = Query(default="", max_length=100),
                 limit: int = Query(default=12, ge=1, le=100),
                 offset: int = Query(default=0, ge=0), user=Depends(current_user)):
    where, params = scope(user)
    if status:
        where += " AND t.status=?"; params.append(status)
    if priority:
        where += " AND t.priority=?"; params.append(priority)
    if q.strip():
        where += " AND (LOWER(t.title) LIKE ? OR LOWER(t.description) LIKE ?)"
        term = "%" + q.strip().lower() + "%"
        params.extend([term, term])
    with db() as d:
        total = d.one("SELECT COUNT(*) AS total FROM tickets t WHERE " + where, params)["total"]
        items = d.all(TICKET_SELECT + " WHERE " + where + " ORDER BY t.updated_at DESC, t.id DESC LIMIT ? OFFSET ?", [*params, limit, offset])
    return {"items": items, "total": total, "limit": limit, "offset": offset}

@app.post("/api/tickets", status_code=201)
def create_ticket(data: TicketCreate, user=Depends(current_user)):
    ticket_id, ts = uid(), now()
    with db() as d:
        d.execute("""INSERT INTO tickets(id,title,description,category,priority,status,reporter_id,assignee_id,created_at,updated_at)
        VALUES(?,?,?,?,?,'Open',?,NULL,?,?)""", (ticket_id,data.title,data.description,data.category,data.priority,user["id"],ts,ts))
        return visible_ticket(d, user, ticket_id)

@app.get("/api/tickets/{ticket_id}")
def get_ticket(ticket_id: str, user=Depends(current_user)):
    with db() as d:
        item = visible_ticket(d, user, ticket_id)
        item["comments"] = d.all("""SELECT c.*, u.name AS author_name FROM comments c JOIN users u ON u.id=c.author_id
        WHERE c.ticket_id=? ORDER BY c.created_at,c.id""", (ticket_id,))
        return item

@app.patch("/api/tickets/{ticket_id}")
def update_ticket(ticket_id: str, data: TicketUpdate, user=Depends(current_user)):
    with db() as d:
        item = visible_ticket(d, user, ticket_id)
        if user["role"] != "admin" and item["assignee_id"] != user["id"]:
            fail(403, "Only administrators and assigned staff can update status.")
        updates, args = [], []
        if data.status is not None:
            updates.append("status=?"); args.append(data.status)
        if "assignee_id" in data.model_fields_set:
            if user["role"] != "admin":
                fail(403, "Only administrators can assign tickets.")
            if data.assignee_id and not d.one("SELECT id FROM users WHERE id=?", (data.assignee_id,)):
                fail(422, "Unknown assignee.")
            updates.append("assignee_id=?"); args.append(data.assignee_id or None)
        if not updates:
            return item
        d.execute("UPDATE tickets SET " + ",".join(updates) + ",updated_at=? WHERE id=?", [*args,now(),ticket_id])
        return visible_ticket(d, user, ticket_id)

@app.post("/api/tickets/{ticket_id}/comments", status_code=201)
def comment(ticket_id: str, data: Comment, user=Depends(current_user)):
    comment_id, ts = uid(), now()
    with db() as d:
        visible_ticket(d, user, ticket_id)
        d.execute("INSERT INTO comments(id,ticket_id,author_id,body,created_at) VALUES(?,?,?,?,?)", (comment_id,ticket_id,user["id"],data.body,ts))
        d.execute("UPDATE tickets SET updated_at=? WHERE id=?", (ts,ticket_id))
    return {"id":comment_id,"ticket_id":ticket_id,"author_id":user["id"],"author_name":user["name"],"body":data.body,"created_at":ts}

app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True), name="frontend")
