import uuid


def new_uuid() -> str:
    return str(uuid.uuid4())


def new_run_id() -> str:
    return "run-" + uuid.uuid4().hex