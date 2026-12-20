import os
import tempfile
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
import jwt
from app.main import app, uid
from app.db import db
from app.security import hash_password, verify_password, issue_token, read_token

class SecurityTests(unittest.TestCase):
    def test_password_hash_and_verify(self):
        password="StrongPassword123"
        first, second = hash_password(password), hash_password(password)
        self.assertNotEqual(first,second)
        self.assertTrue(verify_password(password,first))
        self.assertFalse(verify_password("wrong",first))
        self.assertFalse(verify_password(password,"corrupt"))
    def test_token_validation(self):
        token=issue_token("account-id")
        self.assertEqual(read_token(token),"account-id")
        with self.assertRaises(jwt.InvalidTokenError):
            read_token(token[:-8]+"tampered")

class APITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.env=patch.dict(os.environ, {"SQLITE_PATH":os.path.join(cls.temp.name,"test.db")})
        cls.env.start()
        cls.client=TestClient(app)
        cls.client.__enter__()
        # Clear only the dedicated, explicitly configured CI test database.
        with db() as d:
            if os.getenv("DATABASE_URL"):
                if os.getenv("ALLOW_TEST_DB_RESET")!="1":
                    raise RuntimeError("Use a dedicated test database and ALLOW_TEST_DB_RESET=1.")
                for table in ("comments","tickets","users"):
                    d.execute("DELETE FROM "+table)
            cls.admin_id=uid()
            d.execute("INSERT INTO users(id,name,email,password_hash,role) VALUES(?,?,?,?,?)",
                      (cls.admin_id,"Admin","admin@test.com",hash_password("Testing123!"),"admin"))
        cls.admin=cls.client.post("/api/auth/login",json={"email":"admin@test.com","password":"Testing123!"}).json()
        cls.member=cls.client.post("/api/auth/register",json={"name":"Reporter","email":"reporter@test.com","password":"Testing123!"}).json()
        cls.other=cls.client.post("/api/auth/register",json={"name":"Agent","email":"agent@test.com","password":"Testing123!"}).json()
    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None,None,None)
        cls.env.stop()
        cls.temp.cleanup()
    def headers(self,account):
        return {"Authorization":"Bearer "+account["token"]}
    def create(self,account,title="Network issue"):
        return self.client.post("/api/tickets",headers=self.headers(account),json={"title":title,"description":"Connection intermittently fails.","category":"Technical","priority":"High"})

    def test_health_and_frontend(self):
        self.assertEqual(self.client.get("/api/health").json(),{"status":"ok"})
        response=self.client.get("/")
        self.assertEqual(response.status_code,200)
        self.assertIn("OpsDesk",response.text)
        self.assertIn("Content-Security-Policy",response.headers)
    def test_unauthenticated(self):
        self.assertEqual(self.client.get("/api/tickets").status_code,401)
    def test_duplicate_and_invalid_registration(self):
        data={"name":"Reporter","email":"reporter@test.com","password":"Testing123!"}
        self.assertEqual(self.client.post("/api/auth/register",json=data).status_code,409)
        self.assertEqual(self.client.post("/api/auth/register",json={**data,"email":"bad"}).status_code,422)
    def test_bad_login(self):
        self.assertEqual(self.client.post("/api/auth/login",json={"email":"admin@test.com","password":"bad"}).status_code,401)
    def test_authorization_workflow_and_comments(self):
        response=self.create(self.member)
        self.assertEqual(response.status_code,201)
        ticket=response.json()["id"];path="/api/tickets/"+ticket
        self.assertEqual(self.client.get(path,headers=self.headers(self.other)).status_code,404)
        self.assertEqual(self.client.patch(path,headers=self.headers(self.member),json={"status":"Resolved"}).status_code,403)
        self.assertEqual(self.client.get("/api/users",headers=self.headers(self.member)).status_code,403)
        assigned=self.client.patch(path,headers=self.headers(self.admin),json={"assignee_id":self.other["user"]["id"],"status":"In progress"})
        self.assertEqual(assigned.status_code,200)
        self.assertEqual(assigned.json()["status"],"In progress")
        self.assertEqual(self.client.patch(path,headers=self.headers(self.other),json={"assignee_id":None}).status_code,403)
        updated=self.client.patch(path,headers=self.headers(self.other),json={"status":"Resolved"})
        self.assertEqual(updated.json()["status"],"Resolved")
        comment=self.client.post(path+"/comments",headers=self.headers(self.other),json={"body":"Fixed network configuration."})
        self.assertEqual(comment.status_code,201)
        details=self.client.get(path,headers=self.headers(self.member)).json()
        self.assertEqual(details["comments"][0]["body"],"Fixed network configuration.")
    def test_search_filters_and_pagination(self):
        self.create(self.member,"Distinctive search term")
        self.create(self.member,"Other unrelated request")
        result=self.client.get("/api/tickets",headers=self.headers(self.member),params={"q":"distinctive","priority":"High","status":"Open","limit":1}).json()
        self.assertEqual(result["total"],1)
        self.assertEqual(result["items"][0]["title"],"Distinctive search term")
        self.assertEqual(self.client.get("/api/tickets",headers=self.headers(self.member),params={"limit":0}).status_code,422)
        self.assertEqual(self.client.get("/api/summary",headers=self.headers(self.member)).status_code,200)
    def test_ticket_validation(self):
        response=self.client.post("/api/tickets",headers=self.headers(self.member),json={"title":"x","description":"x","category":"Invalid"})
        self.assertEqual(response.status_code,422)

if __name__=="__main__":unittest.main()
