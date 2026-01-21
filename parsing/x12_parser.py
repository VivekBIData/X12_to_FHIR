from dataclasses import dataclass
from typing import List


@dataclass
class X12Segment:
    tag: str
    elements: List[str]


@dataclass
class X12Document:
    segments: List[X12Segment]
    element_sep: str = "*"
    segment_sep: str = "~"

    @staticmethod
    def from_text(text: str) -> "X12Document":
        # Very common: segment terminator "~"
        # If your files differ, extend detection (ISA segment defines separators).
        seg_sep = "~"
        ele_sep = "*"

        raw_segments = [s.strip() for s in text.split(seg_sep) if s.strip()]
        segments: List[X12Segment] = []
        for rs in raw_segments:
            parts = rs.split(ele_sep)
            tag = parts[0].strip()
            elements = [p.strip() for p in parts[1:]]
            segments.append(X12Segment(tag=tag, elements=elements))
        return X12Document(segments=segments, element_sep=ele_sep, segment_sep=seg_sep)

    def find_all(self, tag: str) -> List[X12Segment]:
        return [s for s in self.segments if s.tag == tag]
