import time
from pathlib import Path
from typing import Iterator, Set


class FolderWatcher:
    def __init__(self, inbound_dir: str, file_glob: str = "*.edi", poll_seconds: int = 2):
        self.inbound = Path(inbound_dir)
        self.glob = file_glob
        self.poll_seconds = poll_seconds
        self.seen: Set[str] = set()

    def loop(self) -> Iterator[Path]:
        while True:
            for p in sorted(self.inbound.glob(self.glob)):
                # Only process stable files (size not changing)
                if p.name in self.seen:
                    continue

                size1 = p.stat().st_size
                time.sleep(0.2)
                size2 = p.stat().st_size
                if size1 != size2:
                    continue

                self.seen.add(p.name)
                yield p

            time.sleep(self.poll_seconds)
