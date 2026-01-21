from typing import Any, Dict, List, Optional
from datetime import datetime

from core.ids import new_uuid


def yyyymmdd_to_date(s: Optional[str]) -> Optional[str]:
    if not s or len(s) != 8 or not s.isdigit():
        return None
    return f"{s[0:4]}-{s[4:6]}-{s[6:8]}"


def x12_gender_to_fhir(code: Optional[str]) -> Optional[str]:
    if not code:
        return None
    c = code.upper()
    if c == "M":
        return "male"
    if c == "F":
        return "female"
    return "unknown"


def map_proc_to_coding(proc_qual: Optional[str], proc_code: Optional[str]) -> Optional[Dict[str, str]]:
    if not proc_code:
        return None
    # basic mapping; extend with NDC, ICD-10-PCS, etc.
    if proc_qual == "CPT":
        return {"system": "http://www.ama-assn.org/go/cpt", "code": proc_code}
    return {"code": proc_code}


def map_diag_to_coding(qual: str, code: str) -> Dict[str, str]:
    # For real implementations: use companion guide rules and qualifier mapping.
    # Many use ICD-10-CM.
    return {"system": "http://hl7.org/fhir/sid/icd-10-cm", "code": code}


def map_278_to_fhir_bundle(extracted: Dict[str, Any], cfg: Dict[str, Any]) -> Dict[str, Any]:
    # IDs
    patient_id = "patient-" + new_uuid()
    payer_id = "payer-" + new_uuid()
    provider_org_id = "provider-org-" + new_uuid()
    coverage_id = "coverage-" + new_uuid()
    claim_id = "claim-" + new_uuid()

    # Patient
    pname = extracted.get("patient", {}).get("name", {}) or {}
    dmg = extracted.get("patient", {}).get("dmg", {}) or {}
    patient = {
        "resourceType": "Patient",
        "id": patient_id,
        "name": [{
            "family": pname.get("last") or "UNKNOWN",
            "given": [pname.get("first")] if pname.get("first") else ["UNKNOWN"]
        }],
        "gender": x12_gender_to_fhir(dmg.get("gender_code")) or "unknown",
    }
    birth = yyyymmdd_to_date(dmg.get("dob_yyyymmdd"))
    if birth:
        patient["birthDate"] = birth

    # Organizations
    payer_name = extracted.get("payer", {}).get("name", {}) or {}
    payer = {
        "resourceType": "Organization",
        "id": payer_id,
        "name": payer_name.get("last") or "PAYER"
    }

    provider_name = extracted.get("provider", {}).get("name", {}) or {}
    provider_org = {
        "resourceType": "Organization",
        "id": provider_org_id,
        "name": provider_name.get("last") or "PROVIDER"
    }

    # Coverage (subscriberId is often REF in real 278; add when you extract it)
    coverage = {
        "resourceType": "Coverage",
        "id": coverage_id,
        "status": "active",
        "beneficiary": {"reference": f"urn:uuid:{patient_id}"},
        "payor": [{"reference": f"urn:uuid:{payer_id}"}],
    }
    # if you extracted member id:
    member_id = (pname.get("id") if pname.get("id_qual") else None)
    if member_id:
        coverage["subscriberId"] = member_id

    # Conditions
    condition_entries = []
    diag_refs = []
    for i, (qual, code) in enumerate(extracted.get("diagnoses", []), start=1):
        cond_id = "condition-" + new_uuid()
        condition = {
            "resourceType": "Condition",
            "id": cond_id,
            "subject": {"reference": f"urn:uuid:{patient_id}"},
            "code": {"coding": [map_diag_to_coding(qual, code)]},
        }
        condition_entries.append({"fullUrl": f"urn:uuid:{cond_id}", "resource": condition})
        diag_refs.append({
            "sequence": i,
            "diagnosisReference": {"reference": f"urn:uuid:{cond_id}"}
        })

    # Claim items (services)
    items = []
    for idx, svc in enumerate(extracted.get("services", []), start=1):
        coding = map_proc_to_coding(svc.get("proc_qual"), svc.get("proc_code"))
        item = {"sequence": idx}
        if coding:
            item["productOrService"] = {"coding": [coding]}
        item["quantity"] = {"value": 1}
        items.append(item)

    claim = {
        "resourceType": "Claim",
        "id": claim_id,
        "status": "active",
        "use": "preauthorization",
        "patient": {"reference": f"urn:uuid:{patient_id}"},
        "insurer": {"reference": f"urn:uuid:{payer_id}"},
        "provider": {"reference": f"urn:uuid:{provider_org_id}"},
        "insurance": [{
            "sequence": 1,
            "focal": True,
            "coverage": {"reference": f"urn:uuid:{coverage_id}"}
        }],
        "created": datetime.utcnow().strftime("%Y-%m-%d"),
        "item": items,
    }
    if diag_refs:
        claim["diagnosis"] = diag_refs

    # Optional: add PAS profile URL as metadata alignment marker
    pas_profile = cfg.get("fhir", {}).get("profile_urls", {}).get("pas_claim_profile")
    if pas_profile:
        claim.setdefault("meta", {}).setdefault("profile", []).append(pas_profile)

    bundle = {
        "resourceType": "Bundle",
        "type": "collection",
        "entry": [
            {"fullUrl": f"urn:uuid:{patient_id}", "resource": patient},
            {"fullUrl": f"urn:uuid:{payer_id}", "resource": payer},
            {"fullUrl": f"urn:uuid:{provider_org_id}", "resource": provider_org},
            {"fullUrl": f"urn:uuid:{coverage_id}", "resource": coverage},
            *condition_entries,
            {"fullUrl": f"urn:uuid:{claim_id}", "resource": claim},
        ]
    }
    return bundle
