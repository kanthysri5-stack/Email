# main.py
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from fastapi import FastAPI, Depends, HTTPException, status, Request, Form, UploadFile, File
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError, jwt
from passlib.context import CryptContext
from pydantic import BaseModel
from typing import List, Optional
import asyncpg
import os
from dotenv import load_dotenv
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
import mimetypes
from starlette.middleware.sessions import SessionMiddleware

# Load environment variables
load_dotenv()

# Configuration
SECRET_KEY = os.getenv("SECRET_KEY", "your-secret-key-here")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30
SMTP_SERVER = os.getenv("SMTP_SERVER", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", 587))
SMTP_USERNAME = "srikanthyella745@gmail.com"
SMTP_PASSWORD = "tzoj iyfw hpwu ujhn"
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:123456@localhost/postgres")

# Models
class User(BaseModel):
    id: int
    email: str
    full_name: str
    disabled: bool = False

class UserInDB(User):
    hashed_password: str

class TokenData(BaseModel):
    email: Optional[str] = None

# Auth setup
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

@asynccontextmanager
async def lifespan(app: FastAPI):
    await initialize_database()
    yield

app = FastAPI(lifespan=lifespan)
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")
app.add_middleware(SessionMiddleware, secret_key=SECRET_KEY)

# Database connection pool
async def get_db():
    conn = await asyncpg.connect(DATABASE_URL)
    try:
        yield conn
    finally:
        await conn.close()

# Auth functions
def verify_password(plain_password: str, hashed_password: str):
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password: str):
    return pwd_context.hash(password)

async def get_user(conn, email: str):
    user = await conn.fetchrow("SELECT * FROM users WHERE email = $1", email)
    if user:
        return UserInDB(**user)

async def authenticate_user(conn, email: str, password: str):
    user = await get_user(conn, email)
    if not user:
        return False
    if not verify_password(password, user.hashed_password):
        return False
    return user

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

async def get_current_user(request: Request, conn = Depends(get_db)):
    token = request.session.get("access_token")
    if not token:
        raise HTTPException(status_code=307, detail="Not authenticated")
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        email: str = payload.get("sub")
        if email is None:
            raise HTTPException(status_code=307, detail="Not authenticated")
        token_data = TokenData(email=email)
    except JWTError:
        raise HTTPException(status_code=307, detail="Not authenticated")
    user = await get_user(conn, email=token_data.email)
    if user is None:
        raise HTTPException(status_code=307, detail="Not authenticated")
    return user

# Email functions
async def send_email_via_smtp(sender: str, recipients: List[str], subject: str, body: str, attachments: List[str] = []):
    msg = MIMEMultipart()
    #msg['From'] = sender
    msg['From'] = "sender@gmail.com"
    msg['To'] = ", ".join(recipients)
    msg['Subject'] = subject

    msg.attach(MIMEText(body, 'html'))

    for file_path in attachments:
        ctype, encoding = mimetypes.guess_type(file_path)
        if ctype is None or encoding is not None:
            ctype = 'application/octet-stream'
        maintype, subtype = ctype.split('/', 1)
        with open(file_path, 'rb') as fp:
            part = MIMEBase(maintype, subtype)
            part.set_payload(fp.read())
            encoders.encode_base64(part)
            part.add_header('Content-Disposition', 'attachment', filename=os.path.basename(file_path))
            msg.attach(part)

    with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
        server.starttls()
        server.login(SMTP_USERNAME, SMTP_PASSWORD)
        server.send_message(msg)

# Database initialization
async def initialize_database():
    conn = await asyncpg.connect(DATABASE_URL)
    try:
        # Create tables if they don't exist
        await conn.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id SERIAL PRIMARY KEY,
                email VARCHAR(255) UNIQUE NOT NULL,
                full_name VARCHAR(255) NOT NULL,
                hashed_password VARCHAR(255) NOT NULL,
                disabled BOOLEAN DEFAULT FALSE,
                created_at TIMESTAMP DEFAULT NOW()
            )
        ''')
        
        await conn.execute('''
            CREATE TABLE IF NOT EXISTS emails (
                id SERIAL PRIMARY KEY,
                sender VARCHAR(255) NOT NULL,
                recipients VARCHAR(255)[] NOT NULL,
                subject VARCHAR(255) NOT NULL,
                body TEXT NOT NULL,
                sent_at TIMESTAMP,
                is_read BOOLEAN DEFAULT FALSE,
                is_draft BOOLEAN DEFAULT FALSE,
                is_trash BOOLEAN DEFAULT FALSE,
                labels VARCHAR(255)[] DEFAULT ARRAY[]::VARCHAR(255)[],
                created_at TIMESTAMP DEFAULT NOW(),
                user_id INTEGER REFERENCES users(id)
            )
        ''')
        
        await conn.execute('''
            CREATE TABLE IF NOT EXISTS attachments (
                id SERIAL PRIMARY KEY,
                email_id INTEGER REFERENCES emails(id),
                file_path VARCHAR(255) NOT NULL,
                original_name VARCHAR(255) NOT NULL,
                size INTEGER NOT NULL,
                uploaded_at TIMESTAMP DEFAULT NOW()
            )
        ''')
        
        await conn.execute('''
            CREATE TABLE IF NOT EXISTS calendar_events (
                id SERIAL PRIMARY KEY,
                title VARCHAR(255) NOT NULL,
                description TEXT,
                start_time TIMESTAMP NOT NULL,
                end_time TIMESTAMP NOT NULL,
                location VARCHAR(255),
                reminder_minutes INTEGER,
                user_id INTEGER REFERENCES users(id),
                created_at TIMESTAMP DEFAULT NOW()
            )
        ''')
        
        await conn.execute('''
            CREATE TABLE IF NOT EXISTS reminders (
                id SERIAL PRIMARY KEY,
                email_id INTEGER REFERENCES emails(id),
                event_id INTEGER REFERENCES calendar_events(id),
                remind_at TIMESTAMP NOT NULL,
                message TEXT NOT NULL,
                is_completed BOOLEAN DEFAULT FALSE,
                user_id INTEGER REFERENCES users(id),
                created_at TIMESTAMP DEFAULT NOW()
            )
        ''')
        
        # Create indexes
        await conn.execute('CREATE INDEX IF NOT EXISTS idx_emails_user_id ON emails(user_id)')
        await conn.execute('CREATE INDEX IF NOT EXISTS idx_emails_is_draft ON emails(is_draft)')
        await conn.execute('CREATE INDEX IF NOT EXISTS idx_emails_is_trash ON emails(is_trash)')
        await conn.execute('CREATE INDEX IF NOT EXISTS idx_emails_sent_at ON emails(sent_at)')
        await conn.execute('CREATE INDEX IF NOT EXISTS idx_events_user_id ON calendar_events(user_id)')
        await conn.execute('CREATE INDEX IF NOT EXISTS idx_reminders_user_id ON reminders(user_id)')
        
    finally:
        await conn.close()

# Exception handler for redirect
@app.exception_handler(HTTPException)
async def custom_http_exception_handler(request, exc):
    if exc.status_code == 307:
        return RedirectResponse(url="/login")
    raise exc

# Routes
@app.post("/token")
async def login_for_access_token(
    request: Request,
    conn = Depends(get_db),
    form_data: OAuth2PasswordRequestForm = Depends()
):
    user = await authenticate_user(conn, form_data.username, form_data.password)
    if not user:
        return templates.TemplateResponse(
            "login.html",
            {
                "request": request,
                "current_user": None,
                "error": "Incorrect email or password"
            },
            status_code=401
        )
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.email}, expires_delta=access_token_expires
    )
    request.session["access_token"] = access_token
    return RedirectResponse(url="/inbox", status_code=303)

@app.post("/register")
async def register_user(
    email: str = Form(...),
    full_name: str = Form(...),
    password: str = Form(...),
    conn = Depends(get_db)
):
    existing_user = await conn.fetchrow("SELECT * FROM users WHERE email = $1", email)
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered")
    hashed_password = get_password_hash(password)
    await conn.execute(
        "INSERT INTO users (email, full_name, hashed_password) VALUES ($1, $2, $3)",
        email, full_name, hashed_password
    )
    return {"message": "User registered successfully"}

@app.get("/", response_class=HTMLResponse)
async def home(request: Request, current_user: User = Depends(get_current_user)):
    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "current_user": current_user,
        }
    )

@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    return templates.TemplateResponse("login.html", {"request": request, "current_user": None})

@app.get("/register", response_class=HTMLResponse)
async def register_page(request: Request):
    return templates.TemplateResponse("register.html", {"request": request, "current_user": None})

@app.get("/inbox", response_class=HTMLResponse)
async def inbox(
    request: Request,
    current_user: User = Depends(get_current_user),
    conn = Depends(get_db)
):
    emails = await conn.fetch(
        "SELECT * FROM emails WHERE user_id = $1 AND is_draft = FALSE AND is_trash = FALSE ORDER BY sent_at DESC",
        current_user.id
    )
    return templates.TemplateResponse(
        "inbox.html",
        {"request": request, "emails": emails, "current_user": current_user}
    )

@app.get("/compose", response_class=HTMLResponse)
async def compose_email(
    request: Request,
    current_user: User = Depends(get_current_user)
):
    return templates.TemplateResponse(
        "compose.html",
        {"request": request, "current_user": current_user}
    )

@app.post("/send-email")
async def send_email(
    request: Request,
    recipients: str = Form(...),
    subject: str = Form(...),
    body: str = Form(...),
    attachments: List[UploadFile] = File([]),
    current_user: User = Depends(get_current_user)
):
    recipient_list = [r.strip() for r in recipients.split(",") if r.strip()]
    files = []
    temp_dir = os.path.join(os.getcwd(), "temp")
    os.makedirs(temp_dir, exist_ok=True)  # Ensure temp directory exists

    for upload in attachments:
        if not upload.filename:  # Skip empty file inputs
            continue
        file_path = os.path.join(temp_dir, upload.filename)
        with open(file_path, "wb") as f:
            f.write(await upload.read())
        files.append(file_path)
    await send_email_via_smtp(
        sender=SMTP_USERNAME,
        recipients=recipient_list,
        subject=subject,
        body=body,
        attachments=files
    )
    # Optionally, remove files after sending
    for file_path in files:
        os.remove(file_path)
    return RedirectResponse(url="/inbox", status_code=303)

@app.get("/logout")
async def logout(request: Request):
    request.session.clear()
    return RedirectResponse(url="/login", status_code=303)
@app.get("/drafts", response_class=HTMLResponse)
async def view_drafts(
    request: Request,
    current_user: User = Depends(get_current_user),
    conn = Depends(get_db)
):
    drafts = await conn.fetch(
        "SELECT * FROM emails WHERE user_id = $1 AND is_draft = TRUE ORDER BY created_at DESC",
        current_user.id
    )
    return templates.TemplateResponse(
        "drafts.html",
        {"request": request, "drafts": drafts, "current_user": current_user}
    )

@app.get("/trash", response_class=HTMLResponse)
async def view_trash(
    request: Request,
    current_user: User = Depends(get_current_user),
    conn = Depends(get_db)
):
    trash = await conn.fetch(
        "SELECT * FROM emails WHERE user_id = $1 AND is_trash = TRUE ORDER BY created_at DESC",
        current_user.id
    )
    return templates.TemplateResponse(
        "trash.html",
        {"request": request, "trash": trash, "current_user": current_user}
    )

@app.post("/move-to-trash/{email_id}")
async def move_to_trash(
    email_id: int,
    current_user: User = Depends(get_current_user),
    conn = Depends(get_db)
):
    await conn.execute(
        "UPDATE emails SET is_trash = TRUE WHERE id = $1 AND user_id = $2",
        email_id, current_user.id
    )
    return {"message": "Email moved to trash"}

@app.post("/restore-from-trash/{email_id}")
async def restore_from_trash(
    email_id: int,
    current_user: User = Depends(get_current_user),
    conn = Depends(get_db)
):
    await conn.execute(
        "UPDATE emails SET is_trash = FALSE WHERE id = $1 AND user_id = $2",
        email_id, current_user.id
    )
    return {"message": "Email restored from trash"}

@app.get("/calendar", response_class=HTMLResponse)
async def view_calendar(
    request: Request,
    current_user: User = Depends(get_current_user),
    conn = Depends(get_db)
):
    events = await conn.fetch(
        "SELECT * FROM calendar_events WHERE user_id = $1 ORDER BY start_time",
        current_user.id
    )
    return templates.TemplateResponse(
        "calendar.html",
        {"request": request, "events": events, "current_user": current_user}
    )

@app.post("/create-event")
async def create_calendar_event(
    title: str = Form(...),
    description: str = Form(...),
    start_time: str = Form(...),
    end_time: str = Form(...),
    location: str = Form(None),
    reminder_minutes: int = Form(None),
    current_user: User = Depends(get_current_user),
    conn = Depends(get_db)
):
    try:
        start_datetime = datetime.fromisoformat(start_time)
        end_datetime = datetime.fromisoformat(end_time)
        
        event_id = await conn.fetchval(
            """
            INSERT INTO calendar_events 
            (title, description, start_time, end_time, location, reminder_minutes, user_id)
            VALUES ($1, $2, $3, $4, $5, $6, $7)
            RETURNING id
            """,
            title, description, start_datetime, end_datetime, 
            location, reminder_minutes, current_user.id
        )
        
        if reminder_minutes:
            remind_at = start_datetime - timedelta(minutes=reminder_minutes)
            await conn.execute(
                """
                INSERT INTO reminders 
                (event_id, remind_at, message, user_id)
                VALUES ($1, $2, $3, $4)
                """,
                event_id, remind_at, f"Reminder: {title}", current_user.id
            )
        
        return RedirectResponse(url="/calendar", status_code=303)
    
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/reminders", response_class=HTMLResponse)
async def view_reminders(
    request: Request,
    current_user: User = Depends(get_current_user),
    conn = Depends(get_db)
):
    reminders = await conn.fetch(
        """
        SELECT r.*, e.title as event_title, em.subject as email_subject
        FROM reminders r
        LEFT JOIN calendar_events e ON r.event_id = e.id
        LEFT JOIN emails em ON r.email_id = em.id
        WHERE r.user_id = $1 AND r.is_completed = FALSE
        ORDER BY r.remind_at
        """,
        current_user.id
    )
    return templates.TemplateResponse(
        "reminders.html",
        {"request": request, "reminders": reminders, "current_user": current_user}
    )
