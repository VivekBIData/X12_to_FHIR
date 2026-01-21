import json
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from typing import Any, Dict, Optional


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class AuditEvent:
    ts: str
    event: str
    status: str = "OK"
    run_id: Optional[str] = None
    file: Optional[str] = None
    extra: Optional[Dict[str, Any]] = None

    @staticmethod
    def stage(run_id: str, file: str, event: str, status: str = "OK", extra: Optional[Dict[str, Any]] = None) -> "AuditEvent":
        return AuditEvent(ts=now_iso(), event=event, status=status, run_id=run_id, file=file, extra=extra)

    @staticmethod
    def system(event: str, status: str = "OK", extra: Optional[Dict[str, Any]] = None) -> "AuditEvent":
        return AuditEvent(ts=now_iso(), event=event, status=status, extra=extra)


class AuditLogger:
    def __init__(self, jsonl_path: str):
        self.path = jsonl_path

    def write(self, ev: AuditEvent) -> None:
        rec = asdict(ev)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
