from typing import Any, Dict, Optional, Tuple, List
from parsing.x12_parser import X12Document, X12Segment


def _nm1_name(seg: X12Segment) -> Dict[str, Optional[str]]:
    # NM1*<entity_id_code>*<entity_type>*Last*First*Middle*Prefix*Suffix*IdQual*Id
    e = seg.elements
    return {
        "last": e[2] if len(e) > 2 else None,
        "first": e[3] if len(e) > 3 else None,
        "id_qual": e[7] if len(e) > 7 else None,
        "id": e[8] if len(e) > 8 else None,
    }


def _dmg(seg: X12Segment) -> Dict[str, Optional[str]]:
    # DMG*D8*YYYYMMDD*<gender>
    e = seg.elements
    dob = e[1] if len(e) > 1 else None
    gender = e[2] if len(e) > 2 else None
    return {"dob_yyyymmdd": dob, "gender_code": gender}


def _hi_diagnoses(seg: X12Segment) -> List[Tuple[str, str]]:
    # HI segments: can contain multiple diagnosis elements like ABK:XXX, ABF:YYY, etc.
    diags = []
    for el in seg.elements:
        if ":" in el:
            qual, code = el.split(":", 1)
            diags.append((qual.strip(), code.strip()))
    return diags


def _sv1_procedure(seg: X12Segment) -> Dict[str, Optional[str]]:
    # SV1*HC:27447*... (CPT example)
    e = seg.elements
    proc = e[0] if len(e) > 0 else None
    code = None
    system = None
    if proc and ":" in proc:
        qual, c = proc.split(":", 1)
        code = c
        # crude qualifier mapping
        system = "CPT" if qual == "HC" else qual
    return {"proc_qual": system, "proc_code": code}


def extract_278_minimum(doc: X12Document) -> Dict[str, Any]:
    out: Dict[str, Any] = {
        "patient": {},
        "payer": {},
        "provider": {},
        "diagnoses": [],
        "services": [],
        "raw": {"segments": len(doc.segments)},
    }

    for seg in doc.segments:
        if seg.tag == "NM1" and len(seg.elements) > 0:
            entity = seg.elements[0]
            if entity == "IL":  # insured/subscriber (often used for patient/subscriber)
                out["patient"]["name"] = _nm1_name(seg)
            elif entity == "PR":  # payer
                out["payer"]["name"] = _nm1_name(seg)
            elif entity in ("1P", "SJ"):  # provider (requesting / service provider varies)
                # keep the first provider encountered as default, extend as needed
                if not out["provider"]:
                    out["provider"]["name"] = _nm1_name(seg)

        elif seg.tag == "DMG":
            out["patient"]["dmg"] = _dmg(seg)

        elif seg.tag == "HI":
            out["diagnoses"].extend(_hi_diagnoses(seg))

        elif seg.tag == "SV1":
            out["services"].append(_sv1_procedure(seg))

    return out
