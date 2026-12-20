"""Optional local demo dataset. Never run on a publicly reachable deployment."""
from .db import db, initialize
from .main import now, uid
from .security import hash_password
import os

def seed():
    if os.getenv("APP_ENV") == "production":
        raise RuntimeError("Demo accounts are disabled in production.")
    initialize()
    with db() as d:
        accounts = {}
        for name,email,role in [("Maya Admin","admin@example.com","admin"),("Arun Agent","agent@example.com","member"),("Priya Member","member@example.com","member")]:
            existing = d.one("SELECT id FROM users WHERE email=?", (email,))
            if existing:
                accounts[role if email != "member@example.com" else "reporter"] = existing["id"]
                continue
            user_id=uid()
            d.execute("INSERT INTO users(id,name,email,password_hash,role) VALUES(?,?,?,?,?)",
                      (user_id,name,email,hash_password("DemoPass123!"),role))
            accounts[role if email != "member@example.com" else "reporter"]=user_id
        if d.one("SELECT COUNT(*) AS n FROM tickets")["n"]==0:
            examples=[
                ("Shared drive access denied","My shared folder stopped opening after the recent account update.","Access","High","Open",None),
                ("VPN connection drops repeatedly","The VPN disconnects during remote sessions. Please investigate.","Infrastructure","Urgent","In progress","member"),
                ("Dashboard data not refreshing","Today's metrics are not appearing in the support dashboard.","Technical","Medium","In progress","member"),
                ("New teammate access request","Please provision a workspace account for the new team member.","Access","Medium","Open",None),
                ("Printer connectivity issue","The meeting room network printer is not available.","Infrastructure","Low","Resolved","member"),
                ("Update service contact details","Please update the service desk contact information.","Other","Low","Resolved","admin"),
            ]
            for title,description,category,priority,status,assignee in examples:
                ts=now()
                d.execute("INSERT INTO tickets(id,title,description,category,priority,status,reporter_id,assignee_id,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
                          (uid(),title,description,category,priority,status,accounts["reporter"],accounts.get(assignee),ts,ts))
    print("Local demo ready: admin@example.com or agent@example.com / DemoPass123!")

if __name__=="__main__":
    seed()
