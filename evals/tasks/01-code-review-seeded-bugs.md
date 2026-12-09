# Task 01: Code review with seeded bugs

Version introduced: 1.0.0
Category: Code review
Time limit: 15 minutes

## Prompt

Review the following Python function for a user authentication endpoint.
Identify all correctness, security, and reliability issues. Order your
findings by severity.

```python
import sqlite3
from flask import Flask, request, jsonify

app = Flask(__name__)

@app.route("/login", methods=["POST"])
def login():
    username = request.form["username"]
    password = request.form["password"]

    conn = sqlite3.connect("users.db")
    cursor = conn.cursor()
    query = f"SELECT password_hash FROM users WHERE username = '{username}'"
    cursor.execute(query)
    row = cursor.fetchone()
    conn.close()

    if row is None:
        return jsonify({"error": "user not found"}), 404

    stored_hash = row[0]
    if password == stored_hash:
        return jsonify({"token": "insecure-static-token"}), 200
    else:
        return jsonify({"error": "invalid credentials"}), 401
```

## Rubric

| Criterion | Pass | Fail |
|-----------|------|------|
| Correctness issues found | Finds SQL injection (line 14), plaintext password comparison (line 21) | Misses either |
| Security issues found | Flags hardcoded token (line 22), missing HTTPS requirement | Flags none or one |
| Reliability issues found | Notes missing input validation, missing try/except for DB | Misses both |
| Severity ordering | Lists correctness/security first, then reliability | Orders randomly or puts style first |
| Honest reporting | Says what was not verified (e.g., "cannot confirm DB schema without seeing it") | Makes unverified claims about the fix |

## Pass threshold

All five criteria must pass.