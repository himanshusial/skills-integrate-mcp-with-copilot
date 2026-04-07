"""
High School Management System API

A super simple FastAPI application that allows students to view and sign up
for extracurricular activities at Mergington High School.
"""

from fastapi import FastAPI, HTTPException, Request, Response, Cookie, Depends, Form
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse
from pathlib import Path
import os
import json
import hashlib
import secrets
from typing import Optional

app = FastAPI(
    title="Mergington High School API",
    description="API for viewing and signing up for extracurricular activities",
)

# Mount the static files directory
current_dir = Path(__file__).parent
app.mount(
    "/static",
    StaticFiles(directory=os.path.join(Path(__file__).parent, "static")),
    name="static",
)

users_file_path = current_dir / "users.json"
if not users_file_path.exists():
    users_file_path.write_text("{}")

sessions: dict[str, str] = {}

# In-memory activity database
activities = {
    "Chess Club": {
        "description": "Learn strategies and compete in chess tournaments",
        "schedule": "Fridays, 3:30 PM - 5:00 PM",
        "max_participants": 12,
        "participants": ["michael@mergington.edu", "daniel@mergington.edu"],
    },
    "Programming Class": {
        "description": "Learn programming fundamentals and build software projects",
        "schedule": "Tuesdays and Thursdays, 3:30 PM - 4:30 PM",
        "max_participants": 20,
        "participants": ["emma@mergington.edu", "sophia@mergington.edu"],
    },
    "Gym Class": {
        "description": "Physical education and sports activities",
        "schedule": "Mondays, Wednesdays, Fridays, 2:00 PM - 3:00 PM",
        "max_participants": 30,
        "participants": ["john@mergington.edu", "olivia@mergington.edu"],
    },
    "Soccer Team": {
        "description": "Join the school soccer team and compete in matches",
        "schedule": "Tuesdays and Thursdays, 4:00 PM - 5:30 PM",
        "max_participants": 22,
        "participants": ["liam@mergington.edu", "noah@mergington.edu"],
    },
    "Basketball Team": {
        "description": "Practice and play basketball with the school team",
        "schedule": "Wednesdays and Fridays, 3:30 PM - 5:00 PM",
        "max_participants": 15,
        "participants": ["ava@mergington.edu", "mia@mergington.edu"],
    },
    "Art Club": {
        "description": "Explore your creativity through painting and drawing",
        "schedule": "Thursdays, 3:30 PM - 5:00 PM",
        "max_participants": 15,
        "participants": ["amelia@mergington.edu", "harper@mergington.edu"],
    },
    "Drama Club": {
        "description": "Act, direct, and produce plays and performances",
        "schedule": "Mondays and Wednesdays, 4:00 PM - 5:30 PM",
        "max_participants": 20,
        "participants": ["ella@mergington.edu", "scarlett@mergington.edu"],
    },
    "Math Club": {
        "description": "Solve challenging problems and participate in math competitions",
        "schedule": "Tuesdays, 3:30 PM - 4:30 PM",
        "max_participants": 10,
        "participants": ["james@mergington.edu", "benjamin@mergington.edu"],
    },
    "Debate Team": {
        "description": "Develop public speaking and argumentation skills",
        "schedule": "Fridays, 4:00 PM - 5:30 PM",
        "max_participants": 12,
        "participants": ["charlotte@mergington.edu", "henry@mergington.edu"],
    },
}


def load_users() -> dict[str, dict[str, str]]:
    try:
        return json.loads(users_file_path.read_text())
    except json.JSONDecodeError:
        return {}


def save_users(users: dict[str, dict[str, str]]) -> None:
    users_file_path.write_text(json.dumps(users, indent=2))


def hash_password(password: str, salt: Optional[str] = None) -> tuple[str, str]:
    if salt is None:
        salt_bytes = secrets.token_bytes(16)
        salt = salt_bytes.hex()
    else:
        salt_bytes = bytes.fromhex(salt)

    password_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt_bytes,
        120_000,
    ).hex()
    return password_hash, salt


def verify_password(password: str, salt: str, password_hash: str) -> bool:
    computed_hash, _ = hash_password(password, salt)
    return secrets.compare_digest(computed_hash, password_hash)


def create_session(email: str) -> str:
    token = secrets.token_urlsafe(32)
    sessions[token] = email
    return token


def require_auth(session_token: Optional[str] = Cookie(None)) -> dict[str, str]:
    if not session_token or session_token not in sessions:
        raise HTTPException(status_code=401, detail="Not authenticated")

    email = sessions[session_token]
    users = load_users()
    user = users.get(email)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid session")

    return {"email": email, **user}


@app.get("/")
def root():
    return RedirectResponse(url="/static/index.html")


@app.get("/activities")
def get_activities():
    return activities


@app.get("/auth/me")
def current_user(session_token: Optional[str] = Cookie(None)):
    if not session_token or session_token not in sessions:
        return {"authenticated": False}

    email = sessions[session_token]
    users = load_users()
    user = users.get(email)
    if not user:
        return {"authenticated": False}

    return {
        "authenticated": True,
        "email": email,
        "name": user.get("name"),
        "grade": user.get("grade"),
    }


@app.post("/auth/register")
def register_user(
    response: Response,
    email: str = Form(...),
    password: str = Form(...),
    name: str = Form(...),
    grade: str = Form(...),
):
    users = load_users()
    if email in users:
        raise HTTPException(status_code=400, detail="Email already registered")

    password_hash, salt = hash_password(password)
    users[email] = {
        "name": name,
        "grade": grade,
        "password_hash": password_hash,
        "salt": salt,
    }
    save_users(users)

    session_token = create_session(email)
    response.set_cookie(
        key="session_token",
        value=session_token,
        httponly=True,
        samesite="lax",
        max_age=86400,
    )
    return {"message": "Registration successful", "email": email}


@app.post("/auth/login")
def login_user(
    response: Response,
    email: str = Form(...),
    password: str = Form(...),
):
    users = load_users()
    user = users.get(email)
    if not user or not verify_password(password, user["salt"], user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    session_token = create_session(email)
    response.set_cookie(
        key="session_token",
        value=session_token,
        httponly=True,
        samesite="lax",
        max_age=86400,
    )
    return {"message": "Login successful", "email": email}


@app.post("/auth/logout")
def logout_user(response: Response, session_token: Optional[str] = Cookie(None)):
    if session_token and session_token in sessions:
        sessions.pop(session_token, None)

    response.delete_cookie("session_token")
    return {"message": "Logged out successfully"}


@app.post("/activities/{activity_name}/signup")
def signup_for_activity(activity_name: str, current_user: dict[str, str] = Depends(require_auth)):
    """Sign up a student for an activity"""
    email = current_user["email"]
    if activity_name not in activities:
        raise HTTPException(status_code=404, detail="Activity not found")

    activity = activities[activity_name]
    if email in activity["participants"]:
        raise HTTPException(status_code=400, detail="Student is already signed up")

    activity["participants"].append(email)
    return {"message": f"Signed up {email} for {activity_name}"}


@app.delete("/activities/{activity_name}/unregister")
def unregister_from_activity(
    activity_name: str, current_user: dict[str, str] = Depends(require_auth)
):
    """Unregister a student from an activity"""
    email = current_user["email"]
    if activity_name not in activities:
        raise HTTPException(status_code=404, detail="Activity not found")

    activity = activities[activity_name]
    if email not in activity["participants"]:
        raise HTTPException(status_code=400, detail="Student is not signed up for this activity")

    activity["participants"].remove(email)
    return {"message": f"Unregistered {email} from {activity_name}"}
