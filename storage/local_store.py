import json
import shutil
from pathlib import Path
from typing import Any, Dict


class LocalStore:
    def write_json(self, out_dir: str, filename: str, data: Dict[str, Any]) -> Path:
        out_path = Path(out_dir) / filename
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        return out_path

    def move_file(self, src: Path, dest_dir: str) -> Path:
        dest = Path(dest_dir) / src.name
        dest.parent.mkdir(parents=True, exist_ok=True)
        return Path(shutil.move(str(src), str(dest)))
