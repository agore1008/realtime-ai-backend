from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from supabase import create_client
from dotenv import load_dotenv
from datetime import datetime
import asyncio
import os

# ==========================
# Load environment variables
# ==========================
load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

app = FastAPI()

# ==========================
# Mock Tools (Internal)
# ==========================
def show_events():
    return [
        {"event_id": "E1", "name": "Abc", "date": "2025-01-20"},
        {"event_id": "E2", "name": "Xyz", "date": "2025-01-25"}
    ]


def book_event(event_name: str):
    return {
        "event_name": event_name,
        "booking_status": "CONFIRMED",
        "seat_number": "A-12"
    }

# ==========================
# Tool / Intent decision logic
# ==========================
def decide_tool_call(user_message: str):
    msg = user_message.lower().strip()

    # -------- Greeting intent --------
    greetings = ["hi", "hello", "hey", "good morning", "good evening"]
    if any(msg == g or msg.startswith(g + " ") for g in greetings):
        return {"name": "greeting", "args": {}}

    # -------- Show events intent --------
    if "event" in msg and any(k in msg for k in ["show", "list", "what", "available","upcoming"]):
        return {"name": "show_events", "args": {}}

    # -------- Book event intent --------
    if "book" in msg and "event" in msg:
    # Case 1: Event name in quotes
        if '"' in user_message:
            event_name = user_message.split('"')[1]
        else:
            # Case 2: Extract last word as event name
            parts = user_message.strip().split()
            event_name = parts[-1]

        return {
            "name": "book_event",
            "args": {"event_name": event_name}
        }

    return None

# ==========================
# Fake LLM streaming
# ==========================
async def fake_llm_stream(text: str):
    for word in text.split():
        await asyncio.sleep(0.15)
        yield word + " "

# ==========================
# WebSocket Endpoint
# ==========================
@app.websocket("/ws/session/{session_id}")
async def websocket_session(ws: WebSocket, session_id: str):
    await ws.accept()

    user_id = "demo_user"
    start_time = datetime.utcnow()

    # Create session record
    supabase.table("sessions").insert({
        "session_id": session_id,
        "user_id": user_id,
        "start_time": start_time.isoformat()
    }).execute()

    try:
        while True:
            # ==========================
            # Receive user message
            # ==========================
            user_message = await ws.receive_text()

            supabase.table("events").insert({
                "session_id": session_id,
                "event_type": "user_message",
                "role": "user",
                "message": user_message
            }).execute()

            # ==========================
            # Decide intent / tool
            # ==========================
            tool_call = decide_tool_call(user_message)
            tool_result = None

            # ==========================
            # Execute tool if applicable
            # ==========================
            if tool_call:
                if tool_call["name"] == "show_events":
                    tool_result = show_events()

                elif tool_call["name"] == "book_event":
                    tool_result = book_event(**tool_call["args"])

                # Log interaction trigger ONLY for real tools
                if tool_call["name"] in ["show_events", "book_event"]:
                    supabase.table("events").insert({
                        "session_id": session_id,
                        "event_type": "interaction_trigger",
                        "trigger_name": tool_call["name"],
                        "trigger_payload": tool_result
                    }).execute()

            # ==========================
            # Generate AI response
            # ==========================
            if tool_call and tool_call["name"] == "greeting":
                ai_response = (
                    "Hello! 👋 I can help you view upcoming events "
                    "or book a seat for an event."
                )

            elif tool_call and tool_call["name"] == "show_events":
                events_text = "\n".join(
                    [f"{e['name']} on {e['date']}" for e in tool_result]
                )
                ai_response = f"Here are the available events:\n{events_text}"

            elif tool_call and tool_call["name"] == "book_event":
                ai_response = (
                    f"Your seat has been booked for {tool_result['event_name']}.\n"
                    f"Seat Number: {tool_result['seat_number']}"
                )

            else:
                ai_response = (
                    "I don’t know the answer to that. "
                    "I can help you view events or book an event."
                )

                # Log unknown intent
                supabase.table("events").insert({
                    "session_id": session_id,
                    "event_type": "unknown_intent",
                    "role": "assistant",
                    "message": user_message
                }).execute()

            # ==========================
            # Stream AI response
            # ==========================
            async for token in fake_llm_stream(ai_response):
                await ws.send_text(token)

            # Log AI response
            supabase.table("events").insert({
                "session_id": session_id,
                "event_type": "ai_response",
                "role": "assistant",
                "message": ai_response
            }).execute()

    except WebSocketDisconnect:
        # ==========================
        # Post-session summarization
        # ==========================
        events = supabase.table("events") \
            .select("event_type, trigger_name") \
            .eq("session_id", session_id) \
            .execute()

        tools_used = {e["trigger_name"] for e in events.data if e["trigger_name"]}
        summary = (
            f"The session contained {len(events.data)} events. "
            f"Tools used: {', '.join(tools_used) if tools_used else 'None'}."
        )

        supabase.table("sessions").update({
            "end_time": datetime.utcnow().isoformat(),
            "summary": summary
        }).eq("session_id", session_id).execute()

        print(f"Session {session_id} ended and summarized.")
