
---

# Realtime AI Backend (WebSockets + Supabase)

## Overview

This project implements a **real-time conversational backend** using **FastAPI WebSockets** and **Supabase**.
It demonstrates streaming responses, tool/function calling, session state management, persistence, and post-session summarization.

---

## Key Features

* Real-time WebSocket communication
* Token-level streaming AI responses (simulated)
* Tool / function calling:

  * `show_events`
  * `book_event`
* Multi-turn, stateful sessions
* Persistent session & event logging (Supabase)
* Session summary generated on disconnect
* Simple HTML frontend for testing

---

## Architecture

```
Browser → WebSocket → FastAPI → Tool Logic → Streaming Response → Supabase
```

---

## Database Schema (Supabase)

### SQL

```sql
create table sessions (
    session_id text primary key,
    user_id text not null,
    start_time timestamp not null,
    end_time timestamp null,
    summary text null,
    created_at timestamp not null default now()
);

create table events (
    id bigserial primary key,
    session_id text not null,
    event_type text not null,
    role text null,
    message text null,
    trigger_name text null,
    trigger_payload jsonb null,
    created_at timestamp not null default now(),

    constraint fk_session
        foreign key (session_id)
        references sessions(session_id)
        on delete cascade
);
```

---

## How to Run

### 1. Install dependencies

```bash
pip install fastapi uvicorn python-dotenv supabase asyncio
```

### 2. Configure environment variables

Create a `.env` file:

```env
SUPABASE_URL=https://<project-id>.supabase.co
SUPABASE_KEY=<anon-public-key>
```

---

### 3. Start the backend

```bash
uvicorn main:app --reload
```

---

### 4. Open the frontend

Open `index.html` in a browser and start chatting.

---

## Example Interaction

```
You: Hello
AI: Hello! 👋 I can help you view upcoming events or book a seat.

You: Show available events
AI: Abc on 2025-01-20, Xyz on 2025-01-25

You: Book event Xyz
AI: Your seat has been booked. Seat Number: A-12
```

---

## Session Flow

1. WebSocket connects → session created
2. User & AI messages logged as events
3. Tools executed when required (interaction triggers)
4. WebSocket disconnects → session summary stored

---

## Notes

* Tool calling is implemented explicitly (no LangGraph).
* Unknown intents return an explicit “I don’t know” response.
* Frontend is intentionally minimal (backend-focused assessment).

---

