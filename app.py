# app.py
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, session
from dotenv import load_dotenv
import stripe
import os
import time
import threading
from uuid import uuid4

# Realtime
from flask_socketio import SocketIO, emit, join_room, leave_room

# Optional MQTT bridge
try:
    import paho.mqtt.client as mqtt
    MQTT_AVAILABLE = True
except ImportError:
    MQTT_AVAILABLE = False

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET", "change-me-to-a-secure-value")

# SocketIO setup
socketio = SocketIO(app, cors_allowed_origins="*")

# In-memory store
users = {}
tracking_rooms = {}  # room_id -> { 'vehicle':..., 'positions': [...], 'owner': user_email }

# Stripe setup
STRIPE_PUBLIC_KEY = os.getenv("STRIPE_PUBLIC_KEY")
STRIPE_SECRET_KEY = os.getenv("STRIPE_SECRET_KEY")
if STRIPE_SECRET_KEY:
    stripe.api_key = STRIPE_SECRET_KEY
else:
    print("⚠️ Stripe keys not set in .env — payment pages may fail.")

# -----------------------
# Routes
# -----------------------
@app.route("/")
def home():
    return render_template("index.html")

@app.route("/register", methods=["GET", "POST"])
def user_register():
    if request.method == "POST":
        username = request.form["username"]
        email = request.form["email"]
        phone = request.form["phone"]
        password = request.form["password"]

        if email in users:
            flash("Email already registered. Please login.", "error")
            return redirect(url_for("user_login"))

        users[email] = {"username": username, "phone": phone, "password": password}
        flash("Registration successful! Please login.", "success")
        return redirect(url_for("user_login"))
    return render_template("user_register.html")

@app.route("/login", methods=["GET", "POST"])
def user_login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]

        if email in users and users[email]["password"] == password:
            session.clear()
            session["user_email"] = email
            flash(f"Welcome, {users[email]['username']}!", "success")
            return redirect(url_for("dashboard"))
        else:
            flash("Invalid email or password", "error")
            return redirect(url_for("user_login"))
    return render_template("user_login.html")

@app.route("/dashboard")
def dashboard():
    if "user_email" not in session:
        flash("Please log in first", "error")
        return redirect(url_for("user_login"))
    user_email = session["user_email"]
    username = users[user_email]["username"]
    return render_template("dashboard.html", username=username)

@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out successfully", "success")
    return redirect(url_for("home"))

@app.route("/booking")
def booking():
    if "user_email" not in session:
        flash("Please log in first", "error")
        return redirect(url_for("user_login"))

    vehicle = request.args.get("vehicle", "car").lower()
    if vehicle not in ["car", "auto", "bike"]:
        flash("Invalid vehicle type", "error")
        return redirect(url_for("dashboard"))

    room_id = str(uuid4())
    tracking_rooms[room_id] = {
        "vehicle": vehicle,
        "positions": [],
        "owner": session["user_email"]
    }
    return render_template("booking.html", vehicle=vehicle, tracking_room=room_id, public_key=STRIPE_PUBLIC_KEY)

@app.route("/payment")
def payment_page():
    return render_template("payment.html", public_key=STRIPE_PUBLIC_KEY)

@app.route("/create-checkout-session", methods=["POST"])
def create_checkout_session():
    try:
        session_data = stripe.checkout.Session.create(
            payment_method_types=['card'],
            line_items=[{
                'price_data': {
                    'currency': 'usd',
                    'product_data': {'name': 'Sample Product'},
                    'unit_amount': 2000,
                },
                'quantity': 1,
            }],
            mode='payment',
            success_url=request.host_url + 'success',
            cancel_url=request.host_url + 'cancel',
        )
        return jsonify({'id': session_data.id})
    except Exception as e:
        return jsonify(error=str(e)), 403

@app.route("/success")
def success():
    return "<h1>✅ Payment Successful!</h1><a href='/dashboard'>Back to Dashboard</a>"

@app.route("/cancel")
def cancel():
    return "<h1>❌ Payment Cancelled</h1><a href='/dashboard'>Back to Dashboard</a>"

@app.route("/live-tracking")
def live_tracking():
    if "user_email" not in session:
        flash("Please log in first", "error")
        return redirect(url_for("user_login"))
    return render_template("live_tracking.html")

# -----------------------
# Socket.IO
# -----------------------
@socketio.on("join_room")
def handle_join(data):
    room = data.get("room")
    join_room(room)
    positions = tracking_rooms.get(room, {}).get("positions", [])
    emit("initial_positions", {"positions": positions}, room=request.sid)

@socketio.on("leave_room")
def handle_leave(data):
    room = data.get("room")
    leave_room(room)

@socketio.on("client_start_simulation")
def start_simulation(data):
    room = data.get("room")
    start = data.get("from")
    end = data.get("to")
    interval = float(data.get("interval", 1.0))

    if not room or not start or not end:
        emit("error", {"msg": "Missing parameters"})
        return
    if room not in tracking_rooms:
        emit("error", {"msg": "Invalid room"})
        return

    def simulate():
        steps = 100
        lat1, lon1 = float(start[0]), float(start[1])
        lat2, lon2 = float(end[0]), float(end[1])
        for i in range(steps + 1):
            t = i / steps
            lat = lat1 + (lat2 - lat1) * t
            lon = lon1 + (lon2 - lon1) * t
            payload = {"lat": lat, "lng": lon, "timestamp": time.time()}
            tracking_rooms[room]["positions"].append(payload)
            socketio.emit("position_update", {"position": payload}, room=room)
            time.sleep(interval)

    threading.Thread(target=simulate, daemon=True).start()
    emit("sim_started", {"msg": "Simulation started"})

@socketio.on("iot_position")
def iot_position(data):
    room = data.get("room")
    lat = data.get("lat")
    lng = data.get("lng")
    if not all([room, lat, lng]):
        return
    payload = {"lat": float(lat), "lng": float(lng), "timestamp": time.time()}
    tracking_rooms.setdefault(room, {"positions": []})["positions"].append(payload)
    socketio.emit("position_update", {"position": payload}, room=room)

# -----------------------
# Optional MQTT bridge
# -----------------------
MQTT_BROKER = os.getenv("MQTT_BROKER", "localhost")
MQTT_PORT = int(os.getenv("MQTT_PORT", 1883))
MQTT_TOPIC_PREFIX = os.getenv("MQTT_TOPIC_PREFIX", "track/")

if MQTT_AVAILABLE and os.getenv("ENABLE_MQTT_BRIDGE", "0") == "1":
    mqtt_client = mqtt.Client()

    def on_connect(client, userdata, flags, rc):
        print(f"MQTT connected (rc={rc})")
        client.subscribe(MQTT_TOPIC_PREFIX + "#")

    def on_message(client, userdata, msg):
        import json
        try:
            payload = json.loads(msg.payload.decode())
            room = payload.get("room") or msg.topic.replace(MQTT_TOPIC_PREFIX, "")
            lat = payload.get("lat")
            lng = payload.get("lng")
            if all([room, lat, lng]):
                data = {"lat": float(lat), "lng": float(lng), "timestamp": time.time()}
                tracking_rooms.setdefault(room, {"positions": []})["positions"].append(data)
                socketio.emit("position_update", {"position": data}, room=room)
        except Exception as e:
            print("MQTT message error:", e)

    mqtt_client.on_connect = on_connect
    mqtt_client.on_message = on_message

    def start_mqtt():
        try:
            mqtt_client.connect(MQTT_BROKER, MQTT_PORT, 60)
            mqtt_client.loop_start()
        except Exception as e:
            print("Failed to start MQTT:", e)

    start_mqtt()
else:
    if not MQTT_AVAILABLE:
        print("paho-mqtt not installed. MQTT bridge disabled.")
    else:
        print("MQTT bridge disabled by env variable.")

# -----------------------
# Run
# -----------------------
if __name__ == "__main__":
    socketio.run(app, host="0.0.0.0", port=int(os.getenv("PORT", 5000)), debug=True)
