import time
import traceback
from pathlib import Path

from core.log import get_logger
from core.audit import AuditLogger, AuditEvent
from ingestion.watcher import FolderWatcher
from parsing.x12_parser import X12Document
from parsing.x278_extract import extract_278_minimum
from transform.fhir_pas_mapper import map_278_to_fhir_bundle
from storage.local_store import LocalStore
from core.ids import new_run_id

import yaml


def load_config(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def ensure_dirs(cfg: dict) -> None:
    for k, p in cfg["paths"].items():
        if k.endswith("_dir") or k.endswith("_fhir_dir"):
            Path(p).mkdir(parents=True, exist_ok=True)
    Path(cfg["paths"]["audit_log"]).parent.mkdir(parents=True, exist_ok=True)


def process_file(file_path: Path, cfg: dict, log, audit: AuditLogger, store: LocalStore) -> None:
    run_id = new_run_id()
    audit.write(AuditEvent.stage(run_id, file_path.name, "INGESTION_START"))

    try:
        raw = file_path.read_text(encoding="utf-8", errors="replace")
        audit.write(AuditEvent.stage(run_id, file_path.name, "READ_OK", extra={"bytes": len(raw.encode("utf-8", "replace"))}))

        # Parse X12
        doc = X12Document.from_text(raw)
        audit.write(AuditEvent.stage(run_id, file_path.name, "PARSE_OK", extra={"segments": len(doc.segments)}))

        # Extract minimum 278 semantics (extendable)
        extracted = extract_278_minimum(doc)
        audit.write(AuditEvent.stage(run_id, file_path.name, "EXTRACT_OK", extra={"extracted_keys": list(extracted.keys())}))

        # Map to FHIR PAS-style bundle (Claim preauth + related)
        bundle = map_278_to_fhir_bundle(extracted, cfg)
        audit.write(AuditEvent.stage(run_id, file_path.name, "TRANSFORM_OK"))

        # Write output
        out_name = file_path.stem + ".fhir.bundle.json"
        out_path = store.write_json(cfg["paths"]["out_fhir_dir"], out_name, bundle)
        audit.write(AuditEvent.stage(run_id, file_path.name, "WRITE_OK", extra={"out": str(out_path)}))

        # Archive original
        store.move_file(file_path, cfg["paths"]["archive_dir"])
        audit.write(AuditEvent.stage(run_id, file_path.name, "ARCHIVE_OK"))

        audit.write(AuditEvent.stage(run_id, file_path.name, "DONE", status="SUCCESS"))
        log.info("Processed %s -> %s", file_path.name, out_path)

    except Exception as e:
        err = f"{type(e).__name__}: {e}"
        audit.write(AuditEvent.stage(run_id, file_path.name, "FAILED", status="ERROR", extra={"error": err, "trace": traceback.format_exc()}))
        log.exception("Failed processing %s", file_path.name)

        # Move to error dir
        try:
            store.move_file(file_path, cfg["paths"]["error_dir"])
            audit.write(AuditEvent.stage(run_id, file_path.name, "MOVED_TO_ERROR_DIR"))
        except Exception:
            pass

        if cfg.get("runtime", {}).get("stop_on_error", False):
            raise


def main():
    cfg = load_config("config.yaml")
    ensure_dirs(cfg)

    log = get_logger()
    audit = AuditLogger(cfg["paths"]["audit_log"])
    store = LocalStore()

    watcher = FolderWatcher(
        inbound_dir=cfg["paths"]["inbound_dir"],
        file_glob=cfg["watch"]["file_glob"],
        poll_seconds=int(cfg["watch"]["poll_seconds"]),
    )

    log.info("Watching folder: %s", cfg["paths"]["inbound_dir"])
    audit.write(AuditEvent.system("SYSTEM_START", extra={"inbound": cfg["paths"]["inbound_dir"]}))

    for file_path in watcher.loop():
        process_file(file_path, cfg, log, audit, store)
        time.sleep(0.1)


if __name__ == "__main__":
    main()
