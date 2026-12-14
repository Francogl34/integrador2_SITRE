from datetime import datetime, timezone
from app.extensions import db, socketio
from app.models.event_log import EventLog

def broadcast_event(event_type, payload, room=None):
    event_entry = EventLog(
        event_type=event_type,
        payload=payload,
        emitted_at=datetime.now(timezone.utc)
    )
    db.session.add(event_entry)
    db.session.commit()

    try:
        if room:
            socketio.emit(event_type, payload, room=room)
        else:
            socketio.emit(event_type, payload)
    except Exception:
        pass

    return event_entry

