# TeamPulse — Real-time Chat Application

Full-stack real-time messaging application with WebSocket communication, JWT authentication, and channel management. Built with Flask-SocketIO for instant message delivery.

## Features

- **Real-time Messaging** — WebSocket-powered instant message delivery via Flask-SocketIO
- **JWT Authentication** — Secure access + refresh token flow with Flask-Login
- **Channel System** — Public/private channels with member management
- **Direct Messages** — Private 1-on-1 conversations
- **Typing Indicators** — See when others are typing
- **Online Status** — Live presence tracking with Redis
- **File Attachments** — Pre-signed S3 URLs for uploads up to 25MB
- **Message Search** — Full-text search across all channels
- **Push Notifications** — Browser notifications for mentions and DMs

## Tech Stack

`Flask` `Flask-SocketIO` `Flask-JWT-Extended` `SQLAlchemy` `PostgreSQL` `Redis` `Celery` `JavaScript`

## Setup

```bash
# Clone & enter directory
cd teampulse

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your DATABASE_URL, REDIS_URL, SECRET_KEY

# Run database migrations
flask db init
flask db migrate
flask db upgrade

# Start Redis (required for SocketIO and Celery)
redis-server

# Start worker (background tasks)
celery -A app.celery worker --loglevel=info

# Start dev server
python app.py
```

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/auth/register` | Create new account |
| POST | `/api/auth/login` | Login, returns JWT |
| POST | `/api/auth/refresh` | Refresh access token |
| GET | `/api/channels` | List all channels |
| POST | `/api/channels` | Create new channel |
| GET | `/api/channels/<id>/messages` | Get message history |
| POST | `/api/channels/<id>/messages` | Send message (REST fallback) |
| GET | `/api/users/me` | Current user profile |

## WebSocket Events

| Event | Direction | Description |
|-------|-----------|-------------|
| `join_channel` | Client → Server | Join a channel room |
| `leave_channel` | Client → Server | Leave a channel room |
| `send_message` | Client → Server | Send a message |
| `new_message` | Server → Client | Broadcast new message |
| `typing_start` | Client → Server | User started typing |
| `typing_stop` | Client → Server | User stopped typing |
| `user_typing` | Server → Client | Broadcast typing indicator |
| `user_online` | Server → Client | User came online |
| `user_offline` | Server → Client | User went offline |

## Architecture

```
teampulse/
├── app.py              # Flask app & SocketIO config
├── models.py           # SQLAlchemy models
├── auth.py             # JWT & authentication
├── socket_events.py   # WebSocket event handlers
├── tasks.py            # Celery background tasks
├── templates/
│   └── index.html      # SPA frontend
├── static/
│   └── js/app.js       # Socket.IO client
├── migrations/         # Flask-Migrate
└── requirements.txt
```

## Environment Variables

```
FLASK_APP=app.py
FLASK_ENV=development
SECRET_KEY=<your-secret-key>
DATABASE_URL=postgresql://user:pass@localhost/teampulse
REDIS_URL=redis://localhost:6379/0
JWT_SECRET_KEY=<your-jwt-secret>
S3_BUCKET=<your-s3-bucket>
```

---

Built with Flask, Flask-SocketIO & PostgreSQL
