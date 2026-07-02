"""
TeamPulse — Real-time Chat Application
Flask + Flask-SocketIO server with JWT auth.
"""
import os
from datetime import timedelta
from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_jwt_extended import (
    JWTManager, create_access_token, create_refresh_token,
    jwt_required, get_jwt_identity, get_jwt
)
from flask_socketio import SocketIO, emit, join_room, leave_room
from flask_cors import CORS
from flask_login import LoginManager
from flask_migrate import Migrate
import bcrypt

app = Flask(__name__, static_folder=None)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "dev-secret-change-in-prod")
app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv(
    "DATABASE_URL", "sqlite:///teampulse.db"
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["JWT_SECRET_KEY"] = os.getenv("JWT_SECRET_KEY", "jwt-dev-secret")
app.config["JWT_ACCESS_TOKEN_EXPIRES"] = timedelta(hours=1)
app.config["JWT_REFRESH_TOKEN_EXPIRES"] = timedelta(days=30)

CORS(app, resources={r"/api/*": {"origins": "*"}})
db = SQLAlchemy(app)
migrate = Migrate(app, db)
jwt = JWTManager(app)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="eventlet")
login_manager = LoginManager()

# ── Models ────────────────────────────────────────────────────────────────────
class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    avatar_url = db.Column(db.String(500), default="")
    is_online = db.Column(db.Boolean, default=False)
    last_seen = db.Column(db.DateTime, default=db.func.now())
    created_at = db.Column(db.DateTime, default=db.func.now())
    messages = db.relationship("Message", backref="author", lazy="dynamic")

    def set_password(self, password):
        self.password_hash = bcrypt.hashpw(
            password.encode("utf-8"), bcrypt.gensalt()
        ).decode("utf-8")

    def check_password(self, password):
        return bcrypt.checkpw(
            password.encode("utf-8"), self.password_hash.encode("utf-8")
        )

    def to_dict(self):
        return {
            "id": self.id,
            "username": self.username,
            "email": self.email,
            "avatar_url": self.avatar_url,
            "is_online": self.is_online,
            "last_seen": self.last_seen.isoformat() if self.last_seen else None,
        }


class Channel(db.Model):
    __tablename__ = "channels"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)
    description = db.Column(db.String(500), default="")
    is_private = db.Column(db.Boolean, default=False)
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    created_at = db.Column(db.DateTime, default=db.func.now())
    messages = db.relationship("Message", backref="channel", lazy="dynamic")


class Message(db.Model):
    __tablename__ = "messages"
    id = db.Column(db.Integer, primary_key=True)
    content = db.Column(db.Text, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    channel_id = db.Column(db.Integer, db.ForeignKey("channels.id"))
    is_direct = db.Column(db.Boolean, default=False)
    recipient_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    is_deleted = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=db.func.now())

    def to_dict(self):
        return {
            "id": self.id,
            "content": self.content,
            "user_id": self.user_id,
            "username": self.author.username,
            "channel_id": self.channel_id,
            "is_direct": self.is_direct,
            "created_at": self.created_at.isoformat(),
        }


# ── Auth Routes ───────────────────────────────────────────────────────────────
@app.route("/api/auth/register", methods=["POST"])
def register():
    data = request.get_json()
    if User.query.filter_by(email=data["email"]).first():
        return jsonify({"error": "Email already registered"}), 409
    if User.query.filter_by(username=data["username"]).first():
        return jsonify({"error": "Username taken"}), 409

    user = User(username=data["username"], email=data["email"])
    user.set_password(data["password"])
    db.session.add(user)
    db.session.commit()

    access_token = create_access_token(identity=user.id)
    refresh_token = create_refresh_token(identity=user.id)
    return jsonify({
        "message": "User registered successfully",
        "user_id": user.id,
        "access_token": access_token,
        "refresh_token": refresh_token,
    }), 201


@app.route("/api/auth/login", methods=["POST"])
def login():
    data = request.get_json()
    user = User.query.filter_by(email=data["email"]).first()
    if not user or not user.check_password(data["password"]):
        return jsonify({"error": "Invalid credentials"}), 401

    user.is_online = True
    db.session.commit()

    access_token = create_access_token(identity=user.id)
    refresh_token = create_refresh_token(identity=user.id)
    return jsonify({
        "access_token": access_token,
        "refresh_token": refresh_token,
        "user": user.to_dict(),
    })


@app.route("/api/auth/refresh", methods=["POST"])
@jwt_required(refresh=True)
def refresh():
    identity = get_jwt_identity()
    access_token = create_access_token(identity=identity)
    return jsonify({"access_token": access_token})


@app.route("/api/auth/logout", methods=["POST"])
@jwt_required()
def logout():
    user_id = get_jwt_identity()
    user = db.session.get(User, user_id)
    if user:
        user.is_online = False
        db.session.commit()
    return jsonify({"message": "Logged out"})


@app.route("/api/users/me", methods=["GET"])
@jwt_required()
def me():
    user_id = get_jwt_identity()
    user = db.session.get(User, user_id)
    return jsonify(user.to_dict())


# ── Channel Routes ────────────────────────────────────────────────────────────
@app.route("/api/channels", methods=["GET"])
@jwt_required()
def list_channels():
    channels = Channel.query.all()
    return jsonify([{
        "id": c.id, "name": c.name, "description": c.description,
        "is_private": c.is_private,
    } for c in channels])


@app.route("/api/channels", methods=["POST"])
@jwt_required()
def create_channel():
    data = request.get_json()
    channel = Channel(
        name=data["name"],
        description=data.get("description", ""),
        is_private=data.get("is_private", False),
        created_by=get_jwt_identity(),
    )
    db.session.add(channel)
    db.session.commit()
    return jsonify({"id": channel.id, "name": channel.name}), 201


@app.route("/api/channels/<int:channel_id>/messages", methods=["GET"])
@jwt_required()
def get_messages(channel_id):
    limit = request.args.get("limit", 50, type=int)
    messages = Message.query.filter_by(
        channel_id=channel_id, is_deleted=False
    ).order_by(Message.created_at.desc()).limit(limit).all()
    return jsonify([m.to_dict() for m in reversed(messages)])


# ── Socket.IO Events ──────────────────────────────────────────────────────────
@socketio.on("connect")
def on_connect():
    token = request.args.get("token")
    if not token:
        return False  # Reject connection
    # In production: verify JWT here
    emit("connected", {"status": "ok"})


@socketio.on("join_channel")
def on_join_channel(data):
    channel_id = data["channel_id"]
    join_room(f"channel_{channel_id}")
    emit("user_joined", {"channel_id": channel_id}, room=f"channel_{channel_id}")


@socketio.on("leave_channel")
def on_leave_channel(data):
    channel_id = data["channel_id"]
    leave_room(f"channel_{channel_id}")


@socketio.on("send_message")
def on_send_message(data):
    msg = Message(
        content=data["content"],
        user_id=data["user_id"],
        channel_id=data["channel_id"],
    )
    db.session.add(msg)
    db.session.commit()
    emit("new_message", msg.to_dict(), room=f"channel_{data['channel_id']}")


@socketio.on("typing_start")
def on_typing_start(data):
    emit("user_typing", {
        "user_id": data["user_id"],
        "username": data["username"],
        "channel_id": data["channel_id"],
    }, room=f"channel_{data['channel_id']}", include_self=False)


@socketio.on("typing_stop")
def on_typing_stop(data):
    emit("user_stopped_typing", {
        "user_id": data["user_id"],
        "channel_id": data["channel_id"],
    }, room=f"channel_{data['channel_id']}", include_self=False)


# ── Setup ─────────────────────────────────────────────────────────────────────
def seed():
    """Seed initial channels."""
    if Channel.query.count() == 0:
        channels = [
            Channel(name="general", description="Team-wide announcements"),
            Channel(name="engineering", description="Engineering discussions"),
            Channel(name="design", description="Design and UX"),
            Channel(name="marketing", description="Marketing team"),
            Channel(name="random", description="Off-topic chat"),
        ]
        db.session.add_all(channels)
        db.session.commit()
        print("Seeded default channels.")


with app.app_context():
    db.create_all()
    seed()

if __name__ == "__main__":
    socketio.run(app, debug=True, port=5000)
