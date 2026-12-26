"""
AeroPhys — веб-сервер FastAPI.
Раздаёт статику фронтенда и REST API ядра.
Запуск: python backend/main.py
"""
from __future__ import annotations

import random
import sys
import uuid
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = Path(__file__).resolve().parent
STATIC_DIR = ROOT / "static"

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import database as db  # noqa: E402
import physics_engine as eng  # noqa: E402

db.init_db()

app = FastAPI(title="AeroPhys", version="2.0.0")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class AnswerPayload(BaseModel):
    answer: str


def pilot_rank(score: int) -> str:
    if score >= 500:
        return "Шеф-инженер"
    if score >= 200:
        return "КВС"
    if score >= 100:
        return "Второй пилот"
    return "Курсант"


def profile_public() -> dict[str, Any]:
    p = db.get_profile()
    return {
        "total_score": p["total_score"],
        "rank": pilot_rank(p["total_score"]),
        "unlocked_levels": p["unlocked_levels"],
        "completed_levels": p["completed_levels"],
        "levels": eng.LEVELS_META,
    }


def _task_public(level_id: int, step: int, seed: int) -> dict[str, Any]:
    rng = random.Random(seed)
    task = eng.generate_task(level_id, step, rng)
    meta = eng.get_level_meta(level_id) or {}
    pub = task.public()
    pub.update(
        {
            "level_id": level_id,
            "step": step,
            "level_name": meta.get("name", ""),
            "formula": meta.get("formula", task.formula),
            "history": meta.get("history", ""),
        }
    )
    return pub


@app.get("/")
async def root() -> FileResponse:
    return FileResponse(str(STATIC_DIR / "index.html"))


@app.get("/api/state")
async def api_state() -> dict[str, Any]:
    return profile_public()


@app.get("/api/telemetry")
async def api_telemetry() -> dict[str, Any]:
    return db.get_error_summary()


@app.post("/api/level/{level_id}/start")
async def api_start_level(level_id: int) -> dict[str, Any]:
    if level_id < 1 or level_id > 20:
        raise HTTPException(status_code=404, detail="Unknown level")
    profile = db.get_profile()
    if level_id not in profile["unlocked_levels"]:
        raise HTTPException(status_code=403, detail="Level is locked")

    session_id = uuid.uuid4().hex
    seed = random.randint(1, 2**31 - 1)
    db.create_session(session_id, level_id, seed)
    task_pub = _task_public(level_id, 1, seed)
    return {"session_id": session_id, "task": task_pub}


@app.post("/api/session/{session_id}/answer")
async def api_answer(session_id: str, payload: AnswerPayload) -> dict[str, Any]:
    session = db.get_session(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")

    level_id = session["level_id"]
    step = session["step"]
    seed = session["seed"]

    rng = random.Random(seed)
    task = eng.generate_task(level_id, step, rng)

    if eng.check_answer(task, payload.answer):
        if step >= 10:
            profile = db.get_profile()
            first_time = not profile["completed_levels"].get(str(level_id), False)
            profile["completed_levels"][str(level_id)] = True
            if first_time:
                profile["total_score"] += 55
            next_level = level_id + 1
            if next_level <= 20 and next_level not in profile["unlocked_levels"]:
                profile["unlocked_levels"].append(next_level)
            db.save_profile(profile)
            db.delete_session(session_id)
            return {
                "correct": True,
                "completed": True,
                "level_id": level_id,
                "next_level_unlocked": next_level if next_level <= 20 else None,
                "first_time": first_time,
                "state": profile_public(),
            }

        new_step = step + 1
        new_seed = random.randint(1, 2**31 - 1)
        db.update_session(session_id, step=new_step, seed=new_seed)
        next_task = _task_public(level_id, new_step, new_seed)
        return {
            "correct": True,
            "completed": False,
            "step": new_step,
            "task": next_task,
        }

    user_val = eng.parse_user_answer(payload.answer)
    err_type = db.classify_error(user_val, task.correct_answer, task.trap)
    db.log_error(
        level_id=level_id,
        step=step,
        error_type=err_type,
        trap=task.trap,
        question=task.question,
        your_answer=payload.answer,
        correct_answer=eng.fmt(task.correct_answer),
    )

    new_seed = random.randint(1, 2**31 - 1)
    db.update_session(session_id, step=1, seed=new_seed)
    reset_task = _task_public(level_id, 1, new_seed)

    return {
        "correct": False,
        "failed_step": step,
        "error_analysis": eng.describe_error(task, payload.answer),
        "reset_to_step": 1,
        "task": reset_task,
    }


@app.post("/api/reset")
async def api_reset() -> dict[str, Any]:
    db.reset_profile()
    return {"ok": True, "state": profile_public()}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host="127.0.0.1",
        port=8000,
        reload=False,
        log_level="info",
    )
