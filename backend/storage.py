"""SQLite persistence for merchant profiles, generation jobs, and feedback."""

from __future__ import annotations

import json
import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator


BACKEND_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = BACKEND_DIR / "data" / "agent.sqlite3"
PROFILE_LIMITS = {
    "name": 120,
    "category": 120,
    "location": 200,
    "signature": 300,
    "offer": 500,
    "targetAudience": 300,
    "audience": 300,
    "personality": 500,
    "vibe": 500,
    "atmosphere": 500,
    "priceRange": 100,
    "promotion": 500,
    "openingHours": 200,
    "brandTone": 300,
    "notes": 1200,
}
PROFILE_LIST_FIELDS = {"preferredStyles": 10, "avoidTopics": 30, "approvedExamples": 10}
FEEDBACK_TYPES = {"liked", "disliked", "published", "rejected", "edited"}
PERSISTED_REQUEST_FIELDS = {
    "goal",
    "audience",
    "platform",
    "duration",
    "intensity",
    "tone",
    "reference",
    "idea",
    "metrics",
    "notes",
    "styleTemplate",
    "visualStyle",
    "script",
    "castMode",
    "voiceStyle",
    "creativeBrief",
    "aspectRatio",
    "resolution",
    "generationMode",
    "referenceTitle",
    "materialCount",
}


class StorageError(Exception):
    """A safe persistence error for API responses."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _db_path() -> Path:
    configured = os.environ.get("AGENT_DB_PATH", "").strip()
    if not configured:
        return DEFAULT_DB_PATH
    path = Path(configured).expanduser()
    if not path.is_absolute():
        path = BACKEND_DIR / path
    return path.resolve()


@contextmanager
def _connect() -> Iterator[sqlite3.Connection]:
    path = _db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=20)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 20000")
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize() -> None:
    with _connect() as connection:
        connection.execute("PRAGMA journal_mode = WAL")
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS merchants (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT '',
                profile_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS video_jobs (
                id TEXT PRIMARY KEY,
                merchant_id TEXT NOT NULL REFERENCES merchants(id) ON DELETE CASCADE,
                state TEXT NOT NULL,
                request_json TEXT NOT NULL,
                plan_json TEXT,
                provider_task_id TEXT,
                provider_status TEXT,
                video_url TEXT,
                error TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_video_jobs_merchant_created
                ON video_jobs(merchant_id, created_at DESC);
            CREATE UNIQUE INDEX IF NOT EXISTS idx_video_jobs_provider_task
                ON video_jobs(provider_task_id) WHERE provider_task_id IS NOT NULL;
            CREATE TABLE IF NOT EXISTS video_feedback (
                id TEXT PRIMARY KEY,
                job_id TEXT NOT NULL REFERENCES video_jobs(id) ON DELETE CASCADE,
                merchant_id TEXT NOT NULL REFERENCES merchants(id) ON DELETE CASCADE,
                feedback_type TEXT NOT NULL,
                note TEXT NOT NULL DEFAULT '',
                metrics_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_feedback_merchant_created
                ON video_feedback(merchant_id, created_at DESC);
            CREATE TABLE IF NOT EXISTS image_jobs (
                id TEXT PRIMARY KEY,
                merchant_id TEXT NOT NULL,
                state TEXT NOT NULL DEFAULT 'pending',
                request_json TEXT NOT NULL DEFAULT '{}',
                images_json TEXT NOT NULL DEFAULT '[]',
                dreams_cost INTEGER NOT NULL DEFAULT 0,
                error TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_image_jobs_merchant_created
                ON image_jobs(merchant_id, created_at DESC);
            CREATE TABLE IF NOT EXISTS user_dreams (
                merchant_id TEXT PRIMARY KEY,
                balance INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL
            );
            """
        )
        connection.execute(
            """UPDATE video_jobs SET state = 'failed', error = ?, updated_at = ?
               WHERE state IN ('planning', 'submitting')""",
            ("服务重启时任务仍未提交给视频服务，请重新生成。", _now()),
        )


def _json_object(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        try:
            decoded = json.loads(value)
            return decoded if isinstance(decoded, dict) else {}
        except ValueError:
            return {}
    return {}


def normalize_profile(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise StorageError("merchant 必须是 JSON 对象。")
    profile: dict[str, Any] = {}
    for key, limit in PROFILE_LIMITS.items():
        value = raw.get(key)
        if value is not None:
            profile[key] = str(value).strip()[:limit]
    for key, max_items in PROFILE_LIST_FIELDS.items():
        value = raw.get(key)
        if isinstance(value, list):
            profile[key] = [str(item).strip()[:300] for item in value[:max_items] if str(item).strip()]
    if not profile.get("name"):
        raise StorageError("商家档案至少需要填写 name。")
    return profile


def save_merchant(raw: Any, merchant_id: str = "") -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise StorageError("merchant 必须是 JSON 对象。")
    merchant_id = str(merchant_id or raw.get("id", "")).strip()
    if merchant_id:
        existing_profile = get_merchant(merchant_id)
        if existing_profile:
            existing_profile.pop("id", None)
            existing_profile.pop("createdAt", None)
            existing_profile.pop("updatedAt", None)
            existing_profile.update(raw)
            raw = existing_profile
    profile = normalize_profile(raw)
    merchant_id = merchant_id or str(uuid.uuid4())
    stamp = _now()
    with _connect() as connection:
        existing = connection.execute(
            "SELECT profile_json, created_at FROM merchants WHERE id = ?", (merchant_id,)
        ).fetchone()
        if existing:
            merged = _json_object(existing["profile_json"])
            merged.update(profile)
            profile = merged
            created_at = existing["created_at"]
        else:
            created_at = stamp
        connection.execute(
            """INSERT INTO merchants(id, name, category, profile_json, created_at, updated_at)
               VALUES(?, ?, ?, ?, ?, ?)
               ON CONFLICT(id) DO UPDATE SET name=excluded.name, category=excluded.category,
                 profile_json=excluded.profile_json, updated_at=excluded.updated_at""",
            (merchant_id, profile["name"], profile.get("category", ""), json.dumps(profile, ensure_ascii=False), created_at, stamp),
        )
    return {"id": merchant_id, **profile, "createdAt": created_at, "updatedAt": stamp}


def get_merchant(merchant_id: str) -> dict[str, Any] | None:
    with _connect() as connection:
        row = connection.execute("SELECT * FROM merchants WHERE id = ?", (merchant_id,)).fetchone()
    if row is None:
        return None
    return {
        "id": row["id"],
        **_json_object(row["profile_json"]),
        "createdAt": row["created_at"],
        "updatedAt": row["updated_at"],
    }


def create_job(merchant_id: str, request_payload: dict[str, Any]) -> dict[str, Any]:
    job_id = str(uuid.uuid4())
    # Store only fields used for generation history. Image data, merchant
    # profiles, credentials, and arbitrary caller fields must never be copied.
    safe_request = {
        key: request_payload[key]
        for key in PERSISTED_REQUEST_FIELDS
        if key in request_payload
    }
    safe_request["hasReferenceImage"] = bool(
        request_payload.get("imageUrl")
        or request_payload.get("imageBase64")
        or request_payload.get("imageBase64List")
    )
    stamp = _now()
    with _connect() as connection:
        connection.execute(
            """INSERT INTO video_jobs(id, merchant_id, state, request_json, created_at, updated_at)
               VALUES(?, ?, 'planning', ?, ?, ?)""",
            (job_id, merchant_id, json.dumps(safe_request, ensure_ascii=False), stamp, stamp),
        )
    return {"id": job_id, "merchantId": merchant_id, "state": "planning", "createdAt": stamp}


def update_job(job_id: str, **fields: Any) -> None:
    allowed = {"state", "plan_json", "provider_task_id", "provider_status", "video_url", "error"}
    updates = {key: value for key, value in fields.items() if key in allowed}
    if not updates:
        return
    updates["updated_at"] = _now()
    assignments = ", ".join(f"{key} = ?" for key in updates)
    values = [json.dumps(value, ensure_ascii=False) if key == "plan_json" and not isinstance(value, str) else value for key, value in updates.items()]
    values.append(job_id)
    with _connect() as connection:
        cursor = connection.execute(f"UPDATE video_jobs SET {assignments} WHERE id = ?", values)
        if cursor.rowcount == 0:
            raise StorageError("找不到视频任务记录。")


def get_job(job_id: str) -> dict[str, Any] | None:
    with _connect() as connection:
        row = connection.execute("SELECT * FROM video_jobs WHERE id = ?", (job_id,)).fetchone()
    if row is None:
        return None
    return _job_dict(row)


def get_job_by_provider_id(provider_task_id: str) -> dict[str, Any] | None:
    with _connect() as connection:
        row = connection.execute(
            "SELECT * FROM video_jobs WHERE provider_task_id = ?", (provider_task_id,)
        ).fetchone()
    return _job_dict(row) if row else None


def _job_dict(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "merchantId": row["merchant_id"],
        "state": row["state"],
        "request": _json_object(row["request_json"]),
        "plan": _json_object(row["plan_json"]),
        "providerTaskId": row["provider_task_id"],
        "providerStatus": row["provider_status"],
        "videoUrl": row["video_url"],
        "error": row["error"],
        "createdAt": row["created_at"],
        "updatedAt": row["updated_at"],
    }


def list_history(merchant_id: str, limit: int = 20) -> list[dict[str, Any]]:
    limit = max(1, min(50, int(limit)))
    with _connect() as connection:
        rows = connection.execute(
            "SELECT * FROM video_jobs WHERE merchant_id = ? ORDER BY created_at DESC LIMIT ?",
            (merchant_id, limit),
        ).fetchall()
    return [_job_dict(row) for row in rows]


def get_dashboard(merchant_id: str) -> dict[str, Any]:
    with _connect() as connection:
        merchant = connection.execute(
            "SELECT id FROM merchants WHERE id = ?", (merchant_id,)
        ).fetchone()
        if merchant is None:
            raise StorageError("找不到这家商户。")
        job_rows = connection.execute(
            """SELECT state, COUNT(*) AS count
               FROM video_jobs WHERE merchant_id = ? GROUP BY state""",
            (merchant_id,),
        ).fetchall()
        feedback_rows = connection.execute(
            """SELECT feedback_type, metrics_json
               FROM video_feedback WHERE merchant_id = ?""",
            (merchant_id,),
        ).fetchall()

    jobs_by_state = {str(row["state"]): int(row["count"]) for row in job_rows}
    feedback_by_type: dict[str, int] = {}
    metrics_totals = {"views": 0, "inquiries": 0, "bookings": 0, "visits": 0}
    for row in feedback_rows:
        feedback_type = str(row["feedback_type"])
        feedback_by_type[feedback_type] = feedback_by_type.get(feedback_type, 0) + 1
        metrics = _json_object(row["metrics_json"])
        for key in metrics_totals:
            value = metrics.get(key)
            if isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 0:
                metrics_totals[key] += value
    return {
        "merchantId": merchant_id,
        "jobs": {
            "total": sum(jobs_by_state.values()),
            "byState": jobs_by_state,
        },
        "feedback": {
            "total": len(feedback_rows),
            "byType": feedback_by_type,
        },
        "metrics": metrics_totals,
    }


def save_feedback(job_id: str, feedback_type: str, note: str = "", metrics: Any = None) -> dict[str, Any]:
    if feedback_type not in FEEDBACK_TYPES:
        raise StorageError("feedbackType 只能是 liked、disliked、published、rejected 或 edited。")
    metric_object = metrics if isinstance(metrics, dict) else {}
    metrics_json = json.dumps(metric_object, ensure_ascii=False)
    if len(metrics_json) > 8000:
        raise StorageError("metrics 内容不能超过 8 KB。")
    feedback_id = str(uuid.uuid4())
    stamp = _now()
    with _connect() as connection:
        row = connection.execute("SELECT merchant_id FROM video_jobs WHERE id = ?", (job_id,)).fetchone()
        if row is None:
            raise StorageError("找不到对应的视频任务。")
        connection.execute(
            """INSERT INTO video_feedback(id, job_id, merchant_id, feedback_type, note, metrics_json, created_at)
               VALUES(?, ?, ?, ?, ?, ?, ?)""",
            (feedback_id, job_id, row["merchant_id"], feedback_type, str(note or "").strip()[:1000], metrics_json, stamp),
        )
    return {"id": feedback_id, "jobId": job_id, "feedbackType": feedback_type, "createdAt": stamp}


def build_memory_context(merchant_id: str, history_limit: int = 5) -> str:
    merchant = get_merchant(merchant_id)
    if not merchant:
        return ""
    history = list_history(merchant_id, history_limit)
    profile: dict[str, Any] = {}
    for key in PROFILE_LIMITS:
        value = merchant.get(key)
        if value:
            profile[key] = str(value)[:120]
    for key in PROFILE_LIST_FIELDS:
        value = merchant.get(key)
        if isinstance(value, list):
            item_limit = 140 if key == "approvedExamples" else 80
            profile[key] = [str(item)[:item_limit] for item in value[:2]]
    memory: dict[str, Any] = {"merchantProfile": profile, "recentVideos": []}
    if history:
        ids = [job["id"] for job in history]
        placeholders = ",".join("?" for _ in ids)
        with _connect() as connection:
            rows = connection.execute(
                f"SELECT job_id, feedback_type, note, metrics_json FROM video_feedback WHERE job_id IN ({placeholders}) ORDER BY created_at DESC",
                ids,
            ).fetchall()
        feedback_by_job: dict[str, dict[str, Any]] = {}
        for row in rows:
            if row["job_id"] not in feedback_by_job:
                metrics = _json_object(row["metrics_json"])
                # Keep the memory prompt bounded while retaining small, useful
                # outcome summaries such as views, inquiries, and bookings.
                if len(json.dumps(metrics, ensure_ascii=False)) > 120:
                    metrics = {}
                feedback_by_job[row["job_id"]] = {
                    "type": row["feedback_type"],
                    "note": row["note"][:80],
                    "metrics": metrics,
                }
        for job in history:
            request = job["request"]
            plan = job["plan"]
            memory["recentVideos"].append(
                {
                    "title": str(plan.get("title", ""))[:80],
                    "styleTemplate": str(request.get("styleTemplate", ""))[:40],
                    "visualStyle": str(request.get("visualStyle", ""))[:40],
                    "state": job["state"],
                    "feedback": feedback_by_job.get(job["id"]),
                }
            )
    serialized = json.dumps(memory, ensure_ascii=False)
    while len(serialized) > 5000 and memory["recentVideos"]:
        memory["recentVideos"].pop()
        serialized = json.dumps(memory, ensure_ascii=False)
    return serialized


# —— 生图任务（异步生成 + 资产库）——

def create_image_job(merchant_id: str, request_payload: dict[str, Any], dreams_cost: int = 0) -> dict[str, Any]:
    job_id = str(uuid.uuid4())
    safe_request = {
        key: request_payload[key]
        for key in ("mode", "prompt", "model", "size", "resolution", "quality", "n")
        if key in request_payload
    }
    stamp = _now()
    with _connect() as connection:
        connection.execute(
            """INSERT INTO image_jobs(id, merchant_id, state, request_json, dreams_cost, created_at, updated_at)
               VALUES(?, ?, 'pending', ?, ?, ?, ?)""",
            (job_id, merchant_id, json.dumps(safe_request, ensure_ascii=False), int(dreams_cost), stamp, stamp),
        )
    return {"id": job_id, "merchantId": merchant_id, "state": "pending", "dreamsCost": int(dreams_cost), "createdAt": stamp}


def update_image_job(job_id: str, **fields: Any) -> None:
    allowed = {"state", "images_json", "error", "dreams_cost"}
    updates = {key: value for key, value in fields.items() if key in allowed}
    if not updates:
        return
    updates["updated_at"] = _now()
    assignments = ", ".join(f"{key} = ?" for key in updates)
    values = [
        json.dumps(value, ensure_ascii=False) if key == "images_json" and not isinstance(value, str) else value
        for key, value in updates.items()
    ]
    values.append(job_id)
    with _connect() as connection:
        cursor = connection.execute(f"UPDATE image_jobs SET {assignments} WHERE id = ?", values)
        if cursor.rowcount == 0:
            raise StorageError("找不到生图任务记录。")


def _image_job_dict(row: sqlite3.Row) -> dict[str, Any]:
    try:
        images = json.loads(row["images_json"] or "[]")
    except (TypeError, ValueError):
        images = []
    return {
        "id": row["id"],
        "merchantId": row["merchant_id"],
        "state": row["state"],
        "request": _json_object(row["request_json"]),
        "images": images if isinstance(images, list) else [],
        "dreamsCost": int(row["dreams_cost"]),
        "error": row["error"],
        "createdAt": row["created_at"],
        "updatedAt": row["updated_at"],
    }


def get_image_job(job_id: str) -> dict[str, Any] | None:
    with _connect() as connection:
        row = connection.execute("SELECT * FROM image_jobs WHERE id = ?", (job_id,)).fetchone()
    return _image_job_dict(row) if row else None


def list_image_jobs(merchant_id: str, limit: int = 30) -> list[dict[str, Any]]:
    limit = max(1, min(100, int(limit)))
    with _connect() as connection:
        rows = connection.execute(
            "SELECT * FROM image_jobs WHERE merchant_id = ? ORDER BY created_at DESC LIMIT ?",
            (merchant_id, limit),
        ).fetchall()
    return [_image_job_dict(row) for row in rows]


# —— 梦想值余额与扣费（定价留待最终确定，当前由调用方传入金额）——

def get_dreams_balance(merchant_id: str) -> int:
    with _connect() as connection:
        row = connection.execute(
            "SELECT balance FROM user_dreams WHERE merchant_id = ?", (merchant_id,)
        ).fetchone()
        if row is None:
            connection.execute(
                "INSERT INTO user_dreams(merchant_id, balance, updated_at) VALUES(?, 0, ?)",
                (merchant_id, _now()),
            )
            return 0
        return int(row["balance"])


def deduct_dreams(merchant_id: str, amount: int) -> int:
    amount = max(0, int(amount))
    stamp = _now()
    with _connect() as connection:
        row = connection.execute(
            "SELECT balance FROM user_dreams WHERE merchant_id = ?", (merchant_id,)
        ).fetchone()
        balance = 0 if row is None else int(row["balance"])
        if row is None:
            connection.execute(
                "INSERT INTO user_dreams(merchant_id, balance, updated_at) VALUES(?, ?, ?)",
                (merchant_id, 0, stamp),
            )
        new_balance = balance - amount
        connection.execute(
            "UPDATE user_dreams SET balance = ?, updated_at = ? WHERE merchant_id = ?",
            (new_balance, stamp, merchant_id),
        )
    return new_balance
