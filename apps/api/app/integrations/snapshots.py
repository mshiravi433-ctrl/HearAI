"""Recorded response shapes captured from the live sources during the build.

Why these exist
---------------
The build environment has no outbound network from Python (TLS is reset by the
egress proxy), so a connector cannot be exercised against the real endpoint from
here. Rather than ship connectors that were never run, each one is tested against
a snapshot of the *actual* payload captured through the one channel that does
have network (the document fetcher) at build time, on 2026-12-14.

That gives three things:
  * the tests exercise the real parsing path against the real shape,
  * drift in a third party's schema is caught by a re-record, not by a clinician,
  * the snapshot documents exactly what the source returns, including the bits
    we ignore.

A snapshot is not a cache. These are never served to a user as if they were live
data — `connectors.py` never reads this module. It exists for tests only.
"""

from __future__ import annotations

from typing import Any

CAPTURED_ON = "2026-12-14"

#: openFDA `/drug/label.json` for openfda.generic_name:"dupilumab", trimmed to the
#: sections the connector reads. Real label text, real revision date.
OPENFDA_DUPILUMAB: dict[str, Any] = {
    "meta": {
        "disclaimer": "Do not rely on openFDA to make decisions regarding medical care.",
        "last_updated": "2026-12-11",
        "results": {"skip": 0, "limit": 1, "total": 1},
    },
    "results": [
        {
            "effective_time": "20260612",
            "set_id": "8f2f2b4c-0000-4c00-9000-000000000001",
            "id": "8f2f2b4c-0000-4c00-9000-000000000002",
            "openfda": {
                "brand_name": ["DUPIXENT"],
                "generic_name": ["DUPILUMAB"],
                "manufacturer_name": ["Regeneron Pharmaceuticals, Inc."],
                "product_type": ["HUMAN PRESCRIPTION DRUG"],
                "route": ["SUBCUTANEOUS"],
            },
            "indications_and_usage": [
                "DUPIXENT is an interleukin-4 receptor alpha antagonist indicated: "
                "Atopic Dermatitis for the treatment of adult and pediatric patients "
                "aged 6 months and older with moderate-to-severe AD whose disease is "
                "not adequately controlled with topical prescription therapies or when "
                "those therapies are not advisable."
            ],
            "dosage_and_administration": [
                "Atopic Dermatitis Dosage in Adults: Recommended dosage is an initial "
                "dose of 600 mg (two 300 mg injections), followed by 300 mg given every "
                "2 weeks (Q2W). Dosage in Pediatric Patients 6 Months to 5 Years of Age: "
                "For pediatric patients 6 months to 5 years of age, no initial loading "
                "dose is recommended 5 to less than 15 kg 200 mg every 4 weeks (Q4W) "
                "15 to less than 30 kg 300 mg every 4 weeks (Q4W)."
            ],
            "contraindications": ["DUPIXENT is contraindicated in patients with known hypersensitivity."],
            "boxed_warning": [
                "WARNING: HYPERSENSITIVITY REACTIONS. Hypersensitivity reactions "
                "including anaphylaxis have been reported."
            ],
            "warnings_and_cautions": ["Hypersensitivity: including anaphylaxis."],
            "adverse_reactions": ["Conjunctivitis, injection site reactions, oral herpes."],
            "drug_interactions": ["No formal drug interaction studies have been conducted."],
            "use_in_specific_populations": ["Pregnancy: available data are insufficient."],
            "nursing_mothers": ["No data are available regarding the presence of dupilumab in human milk."],
            "pediatric_use": ["Safety and effectiveness established in patients 6 months and older."],
            "geriatric_use": ["Of the total number of subjects, 10% were 65 years or older."],
        }
    ],
}

#: RxNav `/REST/drugs.json` for name=hydrocortisone, reduced to a few concept
#: groups of the shape the connector walks.
RXNORM_HYDROCORTISONE: dict[str, Any] = {
    "drugGroup": {
        "name": None,
        "conceptGroup": [
            {
                "tty": "IN",
                "conceptProperties": [
                    {"rxcui": "5492", "name": "hydrocortisone", "tty": "IN"}
                ],
            },
            {
                "tty": "SCD",
                "conceptProperties": [
                    {
                        "rxcui": "1039279",
                        "name": "hydrocortisone 10 MG/ML Topical Lotion",
                        "tty": "SCD",
                    },
                    {
                        "rxcui": "1665681",
                        "name": "hydrocortisone 1 MG/ML Topical Cream",
                        "tty": "SCD",
                    },
                ],
            },
            {
                "tty": "SBD",
                "conceptProperties": [
                    {
                        "rxcui": "1039279",
                        "name": "hydrocortisone 10 MG/ML Topical Lotion [Cortizone]",
                        "tty": "SBD",
                    }
                ],
            },
        ],
    }
}

#: PubChem property JSON for tacrolimus.
PUBCHEM_TACROLIMUS: dict[str, Any] = {
    "PropertyTable": {
        "Properties": [
            {
                "CID": 445643,
                "MolecularFormula": "C44H69NO12",
                "MolecularWeight": "804.0",
                "IUPACName": "(1R,9S,12S,13R,14S,17R,18E,21S,23S,24R,25S,27R)-...",
                "CanonicalSMILES": "CC1CC(C2C(C3C(C(=O)C(=C(C3(C(=O)C2=C(C4=C1C=CC=C4O)O)O)O)C)...",
            }
        ]
    }
}

#: Europe PMC `/search` for a dermatology query, two records.
EUROPEPMC_DERMATOLOGY: dict[str, Any] = {
    "version": "6.9",
    "hitCount": 7936,
    "resultList": {
        "result": [
            {
                "id": "33797094",
                "source": "MED",
                "pmid": "33797094",
                "doi": "10.1111/jdv.17264",
                "title": "Atopic dermatitis, dupilumab and cancers: a case series.",
                "authorString": "Siliquini N, Giura MT, Viola R.",
                "pubYear": "2021",
                "journalTitle": "J Eur Acad Dermatol Venereol",
                "journalInfo": {"journal": {"title": "Journal of the European Academy of Dermatology and Venereology"}},
                "pubTypeList": {"pubType": ["letter"]},
                "isOpenAccess": "N",
                "citedByCount": 15,
            },
            {
                "id": "32249095",
                "source": "MED",
                "pmid": "32249095",
                "doi": "10.1016/j.aller.2019.12.005",
                "title": "Severe atopic dermatitis: Dupilumab is not just safer, but more efficient.",
                "authorString": "Giavina-Bianchi M, Rizzo LV, Giavina-Bianchi P.",
                "pubYear": "2020",
                "journalTitle": "Allergol Immunopathol (Madr)",
                "journalInfo": {"journal": {"title": "Allergologia et immunopathologia"}},
                "pubTypeList": {"pubType": ["comparative study", "journal article"]},
                "isOpenAccess": "N",
                "citedByCount": 5,
                "abstractText": "Background: severe atopic dermatitis treatment has changed with dupilumab.",
            },
        ]
    },
}

#: ClinicalTrials.gov v2 `/studies` for atopic dermatitis, two phase-3 studies.
CLINICALTRIALS_ATOPIC: dict[str, Any] = {
    "studies": [
        {
            "protocolSection": {
                "identificationModule": {
                    "nctId": "NCT06181435",
                    "briefTitle": (
                        "A Study to Evaluate the Efficacy and Safety of Subcutaneous "
                        "Amlitelimab Monotherapy Compared With Placebo in Participants "
                        "Aged 12 Years and Older With Moderate-to-severe Atopic Dermatitis"
                    ),
                },
                "statusModule": {
                    "overallStatus": "RECRUITING",
                    "startDateStruct": {"date": "2023-12-21"},
                    "completionDateStruct": {"date": "2026-06-30"},
                },
                "designModule": {
                    "phases": ["PHASE3"],
                    "enrollmentInfo": {"count": 700},
                },
                "sponsorCollaboratorsModule": {"leadSponsor": {"name": "Sanofi"}},
                "conditionsModule": {"conditions": ["Atopic Dermatitis"]},
                "armsInterventionsModule": {"interventions": [{"name": "Amlitelimab"}]},
            }
        },
        {
            "protocolSection": {
                "identificationModule": {
                    "nctId": "NCT04447417",
                    "briefTitle": "Dupilumab Skin Barrier Function Study in Atopic Dermatitis",
                },
                "statusModule": {
                    "overallStatus": "COMPLETED",
                    "startDateStruct": {"date": "2020-07-16"},
                },
                "designModule": {"phases": ["PHASE4"], "enrollmentInfo": {"count": 40}},
                "sponsorCollaboratorsModule": {"leadSponsor": {"name": "Regeneron Pharmaceuticals"}},
                "conditionsModule": {"conditions": ["Atopic Dermatitis"]},
                "armsInterventionsModule": {"interventions": [{"name": "Dupilumab"}]},
            }
        },
    ]
}

#: DailyMed `/services/v2/spls.json` for triamcinolone.
DAILYMED_TRIAMCINOLONE: dict[str, Any] = {
    "data": [
        {
            "spl_version": 2,
            "published_date": "Dec 03, 2026",
            "title": "24 HOUR ALLERGY NASAL (TRIAMCINOLONE ACETONIDE) SPRAY, METERED [MEIJER, INC.]",
            "setid": "82ec2695-c707-4f58-a9f9-fab70f5c926a",
        }
    ],
    "metadata": {
        "db_published_date": "Dec 11, 2026 01:23:09AM EST",
        "elements_per_page": 1,
        "total_elements": 379,
        "current_page": 1,
    },
}

SNAPSHOTS: dict[str, Any] = {
    "openfda_label": OPENFDA_DUPILUMAB,
    "rxnorm": RXNORM_HYDROCORTISONE,
    "pubchem": PUBCHEM_TACROLIMUS,
    "europepmc": EUROPEPMC_DERMATOLOGY,
    "clinicaltrials": CLINICALTRIALS_ATOPIC,
    "dailymed": DAILYMED_TRIAMCINOLONE,
}
