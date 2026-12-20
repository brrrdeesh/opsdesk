# OpsDesk interview preparation

Do not memorize answers without understanding the code. Run the demo, make a small improvement yourself, and explain the actual design decisions you can defend.

## 60-second introduction

OpsDesk is a full-stack service request management system for internal support teams. A member can submit a request and track its status, while an administrator can see all requests and assign them to staff. Assigned users can resolve requests and post comments. The frontend uses JavaScript to consume a FastAPI REST backend. The database models users, tickets and comments using relational tables and indexes. Authentication uses signed, expiring tokens and salted password hashing; authorization is enforced by the API, not just hidden UI controls. The project includes automated tests, Docker and a CI workflow configuration.

## Demonstration sequence

1. Run the seed and server using the README. Sign in as the member account.
2. Create a request and verify it appears in the dashboard.
3. Sign out and sign in as the administrator. Assign that request to the agent and mark it In progress.
4. Sign in as the agent. Open the assigned request, add a comment, and mark it Resolved.
5. Return to the reporter account and confirm the comment and updated status.
6. Open /docs, show the REST API, and run the tests.
7. Inspect the database indexes and X-Response-Time-Ms header.

## Likely technical questions

- **Why FastAPI?** It supports typed request validation, REST endpoints and generated API documentation. It fits a Python backend and a separate browser UI.
- **How is the frontend connected?** JavaScript calls the backend using fetch with JSON and a bearer token, then renders returned data using DOM text content.
- **How does authentication differ from authorization?** Login validates credentials and issues a signed token; authorization checks which tickets the authenticated user is allowed to access or update.
- **How do you store passwords?** With scrypt, a unique random salt and constant-time hash comparison; not plaintext passwords.
- **How do you prevent SQL injection?** SQL values are passed as bound parameters, not concatenated from raw user input. Query clauses are selected from fixed strings.
- **How is data modeled?** Users report and may be assigned tickets. Tickets have many comments. Foreign keys enforce links and indexes support common queries.
- **How do you test it?** unittest tests hashing and token validation; FastAPI TestClient integration tests cover registration, login, ticket permissions, assignment, comments, filtering and validation.
- **How do you debug or profile it?** Review API status codes and logs, inspect request duration headers, run focused tests and use EXPLAIN QUERY PLAN or PostgreSQL EXPLAIN ANALYZE. No production benchmark has been performed.
- **How does CI work?** The supplied GitHub Actions YAML installs dependencies, checks JS syntax, runs tests on SQLite and a PostgreSQL service, and builds a Docker image. Verify this by pushing the repo and inspecting Actions.
- **Have you deployed it?** The container and database configuration are prepared; actual cloud deployment is not yet verified. For a real deployment, use HTTPS, managed PostgreSQL, secrets, rate limiting, operational monitoring and backups.
- **What would you improve?** Add audit logs, rate limits, automated browser tests, password recovery, migrations and stronger token/session management.

## Suggested growth tasks

- Make a small frontend change and commit it using a feature branch.
- Add a new filtering criterion or ticket history table with tests.
- Run Docker Compose and verify the PostgreSQL integration test against a dedicated test DB.
- Push to your own GitHub repository, open a pull request and verify CI.
- Deploy a secure instance only after reviewing the limitations in README.md.

These steps strengthen your personal understanding and provide genuine evidence for code review, CI and deployment discussions.
