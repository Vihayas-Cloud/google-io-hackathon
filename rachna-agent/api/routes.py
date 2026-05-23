from __future__ import annotations

import json

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from agent.loop import delete_session, get_session, run_agent

router = APIRouter()


class ChatRequest(BaseModel):
    session_id: str
    message: str


@router.post("/chat")
async def chat(req: ChatRequest) -> StreamingResponse:
    async def event_stream():
        try:
            async for event in run_agent(req.session_id, req.message):
                yield json.dumps(event) + "\n"
        except Exception as exc:
            yield json.dumps({"type": "error", "message": str(exc)}) + "\n"
            yield json.dumps({"type": "done"}) + "\n"

    return StreamingResponse(event_stream(), media_type="application/x-ndjson")


@router.get("/session/{session_id}")
async def get_session_state(session_id: str) -> dict:
    session = get_session(session_id)
    return {
        "session_id": session_id,
        "messages": session["messages"],
        "cluster_json": session.get("cluster_json"),
        "diagram": session.get("diagram"),
        "cost_estimate": session.get("cost_estimate"),
    }


@router.delete("/session/{session_id}")
async def clear_session(session_id: str) -> dict:
    delete_session(session_id)
    return {"status": "cleared", "session_id": session_id}
