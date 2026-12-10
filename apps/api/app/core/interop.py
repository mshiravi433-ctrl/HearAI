"""Clinical terminology and interoperability.

The brief asks for HL7 FHIR, DICOM, ICD-10, SNOMED, LOINC and RxNorm. This
module is deliberately smaller than that list, and the gap is the point.

WHAT EXISTS IN THE DATA
    ICD-10-CM codes on all 16 diseases, ICD-9-CM and CPT on all 16 procedures.
    These were entered with the records and can be read straight through.

WHAT DOES NOT EXIST
    There is no SNOMED CT, LOINC or RxNorm content in this repository. Those are
    licensed, large vocabularies distributed through UMLS or the owning body.
    They cannot be bundled here, and inventing plausible-looking codes would be
    the worst possible outcome: a fabricated SNOMED concept id is
    indistinguishable from a real one to anyone who has not memorised the
    ontology, and it would silently corrupt any system that trusted it.

So the module does three things:

  1. EMITS what the data genuinely holds, in a FHIR R4 shape. The exit path
     works and a receiver gets real ICD-10 and CPT codes.
  2. MAPS terminology through an explicit, versioned crosswalk file and refuses
     to emit a code absent from it. The crosswalk starts nearly empty and grows
     only with verified entries.
  3. DECLARES the unmapped surface as structured data, so an integrator knows
     exactly what they will not get rather than discovering it in production.

The FHIR output is a *projection*, not a FHIR server. There is no resource
persistence, no search parameters, no capability statement beyond what is
emitted. Calling it a FHIR implementation would be an overstatement and the
capability declaration says so.

DICOM is not implemented at all. The platform holds no imaging; it holds
descriptions of findings. A DICOM endpoint with nothing behind it would be
theatre.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.core.knowledge import KnowledgeBase

CROSSWALK_FILE = "terminology-crosswalk.json"

#: Systems the platform claims to speak, and how. The `status` field is what an
#: integrator should read before planning on a mapping.
SYSTEM_STATUS: list[dict[str, Any]] = [
    {
        "system": "ICD-10-CM",
        "uri": "http://hl7.org/fhir/sid/icd-10-cm",
        "status": "native",
        "detail_en": "Present on every disease record, entered with the record. Emitted directly.",
        "detail_fa": "روی هر رکورد بیماری موجود است و همراه رکورد وارد شده. مستقیم منتشر می‌شود.",
    },
    {
        "system": "ICD-9-CM",
        "uri": "http://hl7.org/fhir/sid/icd-9-cm",
        "status": "native",
        "detail_en": "Present on procedure records. Legacy coding, emitted for compatibility.",
        "detail_fa": "روی رکوردهای اقدام موجود است. کدگذاری قدیمی، برای سازگاری منتشر می‌شود.",
    },
    {
        "system": "CPT",
        "uri": "http://www.ama-assn.org/go/cpt",
        "status": "native",
        "detail_en": "Present on procedure records. CPT is a licensed AMA code set; the codes here are "
        "record-level reference values and distribution downstream may require a licence.",
        "detail_fa": "روی رکوردهای اقدام موجود است. CPT یک مجموعه کد دارای مجوز AMA است؛ کدهای اینجا "
        "مقادیر مرجع سطح رکورد هستند و توزیع پایین‌دستی ممکن است نیازمند مجوز باشد.",
    },
    {
        "system": "HL7 FHIR R4",
        "uri": "http://hl7.org/fhir",
        "status": "projection",
        "detail_en": "A read-only projection of Condition and Procedure resources. Not a FHIR server: "
        "no persistence, no search, no $everything, no subscriptions.",
        "detail_fa": "یک تصویر فقط-خواندنی از منابع Condition و Procedure. سرور FHIR نیست: بدون "
        "ماندگاری، بدون جست‌وجو، بدون $everything و بدون اشتراک.",
    },
    {
        "system": "SNOMED CT",
        "uri": "http://snomed.info/sct",
        "status": "not_mapped",
        "detail_en": "No SNOMED CT content is held. SNOMED is licensed through UMLS and is not bundled. "
        "Mapping is available only through the crosswalk file and only for entries that exist in it.",
        "detail_fa": "هیچ محتوای SNOMED CT نگهداری نمی‌شود. SNOMED از طریق UMLS مجوز می‌گیرد و همراه "
        "بسته نیست. نگاشت فقط از طریق فایل crosswalk و فقط برای مدخل‌های موجود امکان‌پذیر است.",
    },
    {
        "system": "LOINC",
        "uri": "http://loinc.org",
        "status": "not_mapped",
        "detail_en": "No LOINC codes are held. Laboratory observations in this platform carry free-text "
        "labels, not LOINC codes, and no code is inferred from a label.",
        "detail_fa": "هیچ کد LOINC نگهداری نمی‌شود. مشاهدات آزمایشگاهی این پلتفرم برچسب متنی دارند، نه کد "
        "LOINC، و هیچ کدی از برچسب استنتاج نمی‌شود.",
    },
    {
        "system": "RxNorm",
        "uri": "http://www.nlm.nih.gov/research/umls/rxnorm",
        "status": "not_mapped",
        "detail_en": "No RxNorm CUIs are held. Drugs carry a local slug and an internal class code, "
        "neither of which is an RxNorm identifier.",
        "detail_fa": "هیچ CUI از RxNorm نگهداری نمی‌شود. داروها یک slug محلی و یک کد کلاس داخلی دارند "
        "که هیچ‌کدام شناسه RxNorm نیست.",
    },
    {
        "system": "DICOM",
        "uri": "http://dicom.nema.org",
        "status": "not_implemented",
        "detail_en": "Not implemented. The platform describes imaging findings; it neither stores nor "
        "transmits images, and no DICOM endpoint exists.",
        "detail_fa": "پیاده‌سازی نشده. پلتفرم یافته‌های تصویربرداری را توصیف می‌کند؛ تصویری ذخیره یا "
        "منتقل نمی‌کند و هیچ نقطه پایانی DICOM وجود ندارد.",
    },
]


def _crosswalk_path() -> Path:
    for base in Path(__file__).resolve().parents:
        candidate = base / "data" / "seed" / CROSSWALK_FILE
        if candidate.is_file():
            return candidate
    candidate = Path.cwd() / "data" / "seed" / CROSSWALK_FILE
    if candidate.is_file():
        return candidate
    raise FileNotFoundError(f"{CROSSWALK_FILE} not found under data/seed")


@dataclass
class Crosswalk:
    """Verified concept mappings. Everything absent from here is unmapped."""

    version: str
    entries: dict[str, dict[str, list[dict[str, str]]]]
    notes: dict[str, str]

    def lookup(self, collection: str, local_id: str, system: str) -> list[dict[str, str]]:
        bucket = self.entries.get(collection, {}).get(local_id, {})
        return list(bucket.get(system, []))

    def covered(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for local_map in self.entries.values():
            for systems in local_map.values():
                for system in systems:
                    counts[system] = counts.get(system, 0) + 1
        return counts


@lru_cache(maxsize=1)
def get_crosswalk() -> Crosswalk:
    with _crosswalk_path().open(encoding="utf-8") as handle:
        raw = json.load(handle)
    return Crosswalk(
        version=raw.get("version", "0"),
        entries=raw.get("entries", {}),
        notes=raw.get("notes", {}),
    )


class InteropProjector:
    """Projects knowledge-base records into FHIR R4 resources."""

    def __init__(self, kb: KnowledgeBase, crosswalk: Crosswalk | None = None):
        self.kb = kb
        self.crosswalk = crosswalk or get_crosswalk()

    # --------------------------------------------------------------- FHIR

    def condition(self, disease: dict[str, Any]) -> dict[str, Any]:
        """One `Condition` resource.

        `code` carries the ICD-10 code the record actually holds. `coding` gains
        a SNOMED entry only when the crosswalk has a verified one — the list is
        never padded with a guess to look complete.
        """
        codings: list[dict[str, Any]] = []
        if disease.get("icd10"):
            codings.append(
                {
                    "system": "http://hl7.org/fhir/sid/icd-10-cm",
                    "code": disease["icd10"],
                    "display": disease["name_en"],
                }
            )
        codings.extend(
            self.crosswalk.lookup("disease", disease["slug"], "snomed")
        )

        resource: dict[str, Any] = {
            "resourceType": "Condition",
            "id": f"cardioai-disease-{disease['slug']}",
            "clinicalStatus": {
                "coding": [
                    {
                        "system": "http://terminology.hl7.org/CodeSystem/condition-clinical",
                        "code": "active",
                    }
                ]
            },
            "verificationStatus": {
                "coding": [
                    {
                        "system": "http://terminology.hl7.org/CodeSystem/condition-ver-status",
                        "code": "confirmed",
                        "display": "Confirmed",
                    }
                ]
            },
            "category": [
                {
                    "coding": [
                        {
                            "system": "http://terminology.hl7.org/CodeSystem/condition-category",
                            "code": "problem-list-item",
                        }
                    ]
                }
            ],
            "code": {
                "text": disease["name_en"],
                "coding": codings,
            },
            "note": [
                {
                    "text": (
                        "Reference definition from the CardioAI knowledge base. "
                        "Not a patient's condition. " + disease.get("summary_en", "")
                    )
                }
            ],
            "meta": {
                "tag": [
                    {
                        "system": "https://cardioai.example/provenance",
                        "code": "knowledge-base-reference",
                        "display": "Knowledge-base reference, not a patient record",
                    }
                ]
            },
        }
        return resource

    def procedure(self, procedure: dict[str, Any]) -> dict[str, Any]:
        codings: list[dict[str, Any]] = []
        if procedure.get("cpt"):
            codings.append(
                {
                    "system": "http://www.ama-assn.org/go/cpt",
                    "code": str(procedure["cpt"]),
                    "display": procedure["name_en"],
                }
            )
        if procedure.get("icd9"):
            codings.append(
                {
                    "system": "http://hl7.org/fhir/sid/icd-9-cm",
                    "code": str(procedure["icd9"]),
                    "display": procedure["name_en"],
                }
            )
        codings.extend(self.crosswalk.lookup("procedure", procedure["slug"], "snomed"))

        return {
            "resourceType": "Procedure",
            "id": f"cardioai-procedure-{procedure['slug']}",
            "status": "completed",
            "code": {"text": procedure["name_en"], "coding": codings},
            "note": [
                {
                    "text": "Reference procedure definition. Not a performed procedure on a patient."
                }
            ],
            "meta": {
                "tag": [
                    {
                        "system": "https://cardioai.example/provenance",
                        "code": "knowledge-base-reference",
                    }
                ]
            },
        }

    def bundle(self, resources: list[dict[str, Any]]) -> dict[str, Any]:
        return {
            "resourceType": "Bundle",
            "type": "collection",
            "entry": [{"resource": resource} for resource in resources],
        }

    def conditions(self) -> list[dict[str, Any]]:
        return [self.condition(disease) for disease in self.kb.diseases]

    def procedures(self) -> list[dict[str, Any]]:
        return [self.procedure(procedure) for procedure in self.kb.procedures]

    # -------------------------------------------------------- declarations

    def capability(self) -> dict[str, Any]:
        """What an integrator will actually get.

        Modelled loosely on a FHIR CapabilityStatement's intent — stating
        supported interactions — while being explicit that this is not a FHIR
        server and does not advertise conformance to any profile.
        """
        return {
            "implementation": {
                "name": "CardioAI interoperability projection",
                "kind": "read-only-projection",
                "is_fhir_server": False,
                "is_fhir_conformant": False,
                "conformance_note_en": (
                    "This is not a conformant FHIR server. It emits resource-shaped JSON for "
                    "Condition and Procedure so that a receiving system does not have to parse a "
                    "bespoke format. No FHIR interaction, search parameter, versioning or "
                    "profile validation is implemented."
                ),
                "conformance_note_fa": (
                    "این یک سرور FHIR منطبق نیست. برای Condition و Procedure خروجی JSON به شکل منابع "
                    "منتشر می‌کند تا سامانه گیرنده مجبور به تفسیر قالب اختصاصی نباشد. هیچ تعامل FHIR، "
                    "پارامتر جست‌وجو، نسخه‌بندی یا اعتبارسنجی پروفایل پیاده‌سازی نشده است."
                ),
            },
            "resources": [
                {
                    "type": "Condition",
                    "interactions": ["read (bulk export only)"],
                    "search_params": [],
                },
                {
                    "type": "Procedure",
                    "interactions": ["read (bulk export only)"],
                    "search_params": [],
                },
            ],
            "terminology": SYSTEM_STATUS,
            "crosswalk": {
                "version": self.crosswalk.version,
                "covered": self.crosswalk.covered(),
                "rule_en": "A code appears in output only if it is present in the source record or the "
                "crosswalk. No code is generated, inferred or guessed.",
                "rule_fa": "کدی در خروجی می‌آید فقط اگر در رکورد منبع یا crosswalk باشد. هیچ کدی تولید، "
                "استنتاج یا حدس زده نمی‌شود.",
                "notes": self.crosswalk.notes,
            },
            "unmapped": self.unmapped_surface(),
        }

    def unmapped_surface(self) -> dict[str, Any]:
        """Exactly which records lack which codes. Silence would be misleading."""
        missing_icd10 = [
            disease["slug"] for disease in self.kb.diseases if not disease.get("icd10")
        ]
        missing_cpt = [
            procedure["slug"] for procedure in self.kb.procedures if not procedure.get("cpt")
        ]
        snomed_diseases = [
            disease["slug"]
            for disease in self.kb.diseases
            if self.crosswalk.lookup("disease", disease["slug"], "snomed")
        ]
        snomed_procedures = [
            procedure["slug"]
            for procedure in self.kb.procedures
            if self.crosswalk.lookup("procedure", procedure["slug"], "snomed")
        ]
        return {
            "diseases_without_icd10": missing_icd10,
            "procedures_without_cpt": missing_cpt,
            "diseases_with_snomed": snomed_diseases,
            "procedures_with_snomed": snomed_procedures,
            "diseases_unmapped_to_snomed": len(self.kb.diseases) - len(snomed_diseases),
            "drugs_unmapped_to_rxnorm": len(self.kb.drugs),
            "observations_unmapped_to_loinc": True,
            "statement_en": (
                f"{len(self.kb.diseases) - len(snomed_diseases)} of {len(self.kb.diseases)} diseases and "
                f"all {len(self.kb.drugs)} drugs have no SNOMED or RxNorm mapping. They will import "
                "with local identifiers and a display name only."
            ),
            "statement_fa": (
                f"{len(self.kb.diseases) - len(snomed_diseases)} از {len(self.kb.diseases)} بیماری و همه "
                f"{len(self.kb.drugs)} دارو هیچ نگاشت SNOMED یا RxNorm ندارند. با شناسه محلی و تنها نام "
                "نمایشی وارد می‌شوند."
            ),
        }


def build_capability(kb: KnowledgeBase) -> dict[str, Any]:
    return InteropProjector(kb).capability()
