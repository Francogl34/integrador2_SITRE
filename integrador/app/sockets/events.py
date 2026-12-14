from flask import request
from flask_socketio import join_room, leave_room, emit
from app.extensions import socketio

@socketio.on("connect")
def handle_connect():
    emit("connection_ack", {"status": "connected", "sid": request.sid})

@socketio.on("disconnect")
def handle_disconnect():
    pass

@socketio.on("join")
def handle_join(data):
    room = data.get("room", "emergency_board")
    join_room(room)
    emit("room_joined", {"room": room, "status": "ok"})

@socketio.on("leave")
def handle_leave(data):
    room = data.get("room", "emergency_board")
    leave_room(room)
    emit("room_left", {"room": room, "status": "ok"})

