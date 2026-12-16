
from pathlib import Path
from datetime import datetime
from io import BytesIO
import logging
import re
import tempfile
import threading
import time
import uuid
from typing import List, Optional

import pandas as pd

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from extraction.data_validator import validate_seat_matrix
from extraction.extract_all_pages import extract_pdf_records
from export_generators import create_final_choices_pdf, create_final_choices_workbook

# =====================================================
# 1. PROJECT CONFIGURATION
# =====================================================

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "output"

POSSIBLE_FILES = [
    "tnea_2026_with_master_districts_updated.csv",
    "tnea_2026_with_master_districts.csv",
    "tnea_2026_with_districts.csv",
    "tnea_2026_with_districts_updated.csv"
]

COMMUNITIES = [
    "OC", "BC", "BCM", "MBC", "SC", "SCA", "ST"
]

MAX_UPLOAD_BYTES = 25 * 1024 * 1024
UPLOAD_SESSION_TTL_SECONDS = 2 * 60 * 60
MAX_UPLOAD_SESSIONS = 100
UPLOAD_TEMP_DIR = Path(tempfile.gettempdir()) / "tnea-smartpath-upload-tmp"
UPLOAD_SESSIONS = {}
UPLOAD_SESSIONS_LOCK = threading.RLock()
logger = logging.getLogger("tnea_smartpath.upload")


# =====================================================
# 2. FASTAPI APPLICATION
# =====================================================

app = FastAPI(
    title="TNEA SmartPath API",
    description="TNEA College Recommendation Backend",
    version="1.0.0"
)


# =====================================================
# 3. CORS CONFIGURATION
# =====================================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)


# =====================================================
# 4. FIND DATASET
# =====================================================

def find_dataset():

    for filename in POSSIBLE_FILES:

        file_path = OUTPUT_DIR / filename

        if file_path.exists():
            return file_path

    raise FileNotFoundError(
        "District-mapped TNEA dataset not found "
        "inside the output folder."
    )


# =====================================================
# 5. LOAD DATASET
# =====================================================

def load_dataset():

    file_path = find_dataset()

    df = pd.read_csv(
        file_path,
        encoding="utf-8-sig"
    )

    df.columns = (
        df.columns
        .str.strip()
        .str.lower()
    )

    required_columns = [
        "college_code",
        "college_name",
        "branch_code",
        "branch_name",
        "district"
    ]

    missing = [
        column for column in required_columns
        if column not in df.columns
    ]

    if missing:
        raise ValueError(
            f"Missing dataset columns: {missing}"
        )

    for column in required_columns:

        df[column] = (
            df[column]
            .fillna("")
            .astype(str)
            .str.strip()
        )

    for community in COMMUNITIES:

        column = community.lower()

        if column not in df.columns:
            raise ValueError(
                f"Missing seat column: {community}"
            )

        df[column] = pd.to_numeric(
            df[column],
            errors="coerce"
        ).fillna(0)

    if "total" in df.columns:

        df["total"] = pd.to_numeric(
            df["total"],
            errors="coerce"
        ).fillna(0)

    return df


# Load dataset once when application starts
try:
    df = load_dataset()
    DATASET_ERROR = None
    print("TNEA dataset loaded successfully!")
    print("Total records:", len(df))

except Exception as error:
    df = pd.DataFrame()
    DATASET_ERROR = str(error)
    print("Dataset loading error:", error)


def cleanup_expired_upload_sessions(now=None):
    current_time = time.time() if now is None else now
    with UPLOAD_SESSIONS_LOCK:
        expired_ids = [
            upload_id
            for upload_id, session in UPLOAD_SESSIONS.items()
            if current_time - session["created_at"] > UPLOAD_SESSION_TTL_SECONDS
        ]
        for upload_id in expired_ids:
            del UPLOAD_SESSIONS[upload_id]


def get_upload_session(upload_id):
    cleanup_expired_upload_sessions()
    with UPLOAD_SESSIONS_LOCK:
        session = UPLOAD_SESSIONS.get(upload_id)
    if session is None:
        raise HTTPException(
            status_code=404,
            detail="Upload session not found or expired. Upload the seat matrix again.",
        )
    return session


def get_college_district_lookup():
    if df.empty or "college_code" not in df.columns or "district" not in df.columns:
        return {}

    college_metadata = df[["college_code", "district"]].copy()
    college_metadata["college_code"] = (
        college_metadata["college_code"].fillna("").astype(str).str.strip()
    )
    college_metadata["district"] = (
        college_metadata["district"].fillna("").astype(str).str.strip()
    )
    college_metadata = college_metadata[
        (college_metadata["college_code"] != "")
        & (college_metadata["district"] != "")
    ].drop_duplicates(subset=["college_code"], keep="first")

    return dict(zip(college_metadata["college_code"], college_metadata["district"]))


def detect_counselling_stage(context_text):
    matches = set()
    round_pattern = re.compile(
        r"\b(?:COUNSELLING\s+)?(?:ROUND|PHASE)\s*[-:#]?\s*"
        r"(IV|III|II|I|[1-9])\b",
        re.IGNORECASE,
    )
    ordinal_pattern = re.compile(
        r"\b(FIRST|SECOND|THIRD)\s+(?:COUNSELLING\s+)?ROUND\b",
        re.IGNORECASE,
    )
    ordinal_values = {"FIRST": "Round 1", "SECOND": "Round 2", "THIRD": "Round 3"}
    roman_values = {"I": "1", "II": "2", "III": "3", "IV": "4"}

    for match in round_pattern.finditer(context_text):
        token = match.group(1).upper()
        matches.add(f"Round {roman_values.get(token, token)}")
    for match in ordinal_pattern.finditer(context_text):
        matches.add(ordinal_values[match.group(1).upper()])

    if len(matches) == 1:
        value = next(iter(matches))
        return {
            "value": value,
            "status": "detected",
            "source": "document",
            "confirmed_value": None,
        }
    return {
        "value": None,
        "status": "confirmation_required",
        "source": None,
        "confirmed_value": None,
    }


def detect_quota(context_text):
    has_75_percent = bool(re.search(r"\b7\.5\s*%", context_text, re.IGNORECASE))
    has_government_school = bool(
        re.search(r"\b(?:government|govt\.?)\s+schools?\b", context_text, re.IGNORECASE)
    )
    has_general_academic = bool(
        re.search(r"\bgeneral\s+academic\b", context_text, re.IGNORECASE)
    )
    detected = set()

    if has_75_percent and has_government_school:
        detected.add("7.5% Government School")
    if has_general_academic and not has_75_percent:
        detected.add("General Academic")

    if len(detected) == 1:
        value = next(iter(detected))
        return {
            "value": value,
            "status": "detected",
            "source": "document",
            "confirmed_value": None,
        }
    return {
        "value": None,
        "status": "confirmation_required",
        "source": None,
        "confirmed_value": None,
    }


def make_upload_options(upload_df):
    available_communities = [
        community for community in COMMUNITIES
        if community.lower() in upload_df.columns
    ]
    districts = sorted(
        {
            district
            for district in upload_df["district"].unique()
            if district
        },
        key=str.casefold,
    )
    branches = (
        upload_df[
            (upload_df["branch_code"] != "")
            & (upload_df["branch_name"] != "")
        ][["branch_code", "branch_name"]]
        .drop_duplicates()
        .sort_values(["branch_name", "branch_code"])
        .to_dict(orient="records")
    )
    return {
        "communities": available_communities,
        "districts": districts,
        "branches": branches,
        "total_districts": len(districts),
        "total_branches": len(branches),
    }


@app.post("/api/upload-seat-matrix")
async def upload_seat_matrix(file: UploadFile = File(...)):
    cleanup_expired_upload_sessions()

    if not file.filename:
        raise HTTPException(status_code=400, detail="Choose a PDF file to upload.")

    filename = file.filename.replace("\\", "/").split("/")[-1]
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=415, detail="Upload a file with a .pdf extension.")

    UPLOAD_TEMP_DIR.mkdir(parents=True, exist_ok=True)
    temporary_path = UPLOAD_TEMP_DIR / f"{uuid.uuid4().hex}.pdf"
    size_bytes = 0
    header = b""

    try:
        with temporary_path.open("wb") as temporary_file:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                size_bytes += len(chunk)
                if size_bytes > MAX_UPLOAD_BYTES:
                    raise HTTPException(
                        status_code=413,
                        detail="PDF exceeds the 25 MB upload limit.",
                    )
                if len(header) < 1024:
                    header += chunk[: 1024 - len(header)]
                temporary_file.write(chunk)

        if size_bytes == 0:
            raise HTTPException(status_code=400, detail="The selected PDF is empty.")
        if b"%PDF-" not in header:
            raise HTTPException(
                status_code=415,
                detail="The selected file is not a valid PDF document.",
            )

        try:
            extracted_df, extraction_summary = await run_in_threadpool(
                extract_pdf_records,
                temporary_path,
            )
        except (OSError, ValueError) as error:
            raise HTTPException(
                status_code=422,
                detail=f"The PDF could not be extracted: {error}",
            ) from error
        except Exception as error:
            logger.exception("Unexpected PDF extraction failure")
            raise HTTPException(
                status_code=422,
                detail="The PDF could not be read as a supported TNEA seat matrix.",
            ) from error

        if extracted_df.empty:
            raise HTTPException(
                status_code=422,
                detail={
                    "message": "No seat-matrix records could be extracted.",
                    "extraction_summary": {
                        "pages": extraction_summary["pages"],
                        "rows_extracted": 0,
                        "rows_skipped": extraction_summary["rows_skipped"],
                        "issue_samples": extraction_summary["issue_samples"],
                    },
                },
            )

        validation = validate_seat_matrix(extracted_df)
        if not validation["valid"]:
            raise HTTPException(
                status_code=422,
                detail={
                    "message": "Seat-matrix validation failed.",
                    "validation": validation,
                    "extraction_summary": {
                        "pages": extraction_summary["pages"],
                        "rows_extracted": extraction_summary["rows_extracted"],
                        "rows_skipped": extraction_summary["rows_skipped"],
                    },
                },
            )
        if extraction_summary["rows_skipped"]:
            validation["warnings"].append(
                f"{extraction_summary['rows_skipped']} table rows could not be extracted."
            )

        upload_df = extracted_df.copy()
        upload_df.columns = [column.strip().lower() for column in upload_df.columns]
        upload_df = upload_df.rename(columns={"total": "total"})
        for column in ["college_code", "college_name", "branch_code", "branch_name"]:
            upload_df[column] = upload_df[column].fillna("").astype(str).str.strip()
        upload_df["college_code"] = upload_df["college_code"].str.replace(r"\.0$", "", regex=True)
        for community in COMMUNITIES:
            column = community.lower()
            upload_df[column] = pd.to_numeric(upload_df[column], errors="raise").astype("int64")
        upload_df["total"] = pd.to_numeric(upload_df["total"], errors="raise").astype("int64")

        # Districts are static college metadata only; uploaded seat counts remain untouched.
        district_lookup = get_college_district_lookup()
        upload_df["district"] = upload_df["college_code"].map(district_lookup).fillna("")
        unmapped_count = int((upload_df["district"] == "").sum())
        if unmapped_count:
            validation["warnings"].append(
                f"{unmapped_count} extracted rows have no college district mapping."
            )

        options = make_upload_options(upload_df)
        if not options["districts"]:
            raise HTTPException(
                status_code=422,
                detail={
                    "message": "No district metadata could be matched to this PDF's college codes.",
                    "validation": validation,
                },
            )

        upload_id = uuid.uuid4().hex
        document = {
            "filename": filename,
            "size_bytes": size_bytes,
            "pages": extraction_summary["pages"],
            "counselling_stage": detect_counselling_stage(
                extraction_summary["context_text"]
            ),
            "quota": detect_quota(extraction_summary["context_text"]),
        }

        with UPLOAD_SESSIONS_LOCK:
            if len(UPLOAD_SESSIONS) >= MAX_UPLOAD_SESSIONS:
                raise HTTPException(
                    status_code=503,
                    detail="Upload capacity is currently full. Try again later.",
                )
            UPLOAD_SESSIONS[upload_id] = {
                "created_at": time.time(),
                "records": upload_df,
                "document": document,
            }

        return {
            "upload_id": upload_id,
            "document": document,
            "extraction_summary": {
                "pages": extraction_summary["pages"],
                "records_extracted": len(upload_df),
                "unique_colleges": int(upload_df["college_code"].nunique()),
                "unique_branches": int(upload_df["branch_code"].nunique()),
                "unmapped_district_rows": unmapped_count,
                "rows_skipped": extraction_summary["rows_skipped"],
                "issue_samples": extraction_summary["issue_samples"],
            },
            "validation": validation,
            "options": options,
        }
    finally:
        await file.close()
        if temporary_path.exists():
            temporary_path.unlink()


@app.delete("/api/upload-seat-matrix/{upload_id}")
def delete_upload_session(upload_id: str):
    cleanup_expired_upload_sessions()
    with UPLOAD_SESSIONS_LOCK:
        if upload_id not in UPLOAD_SESSIONS:
            raise HTTPException(
                status_code=404,
                detail="Upload session not found or expired.",
            )
        del UPLOAD_SESSIONS[upload_id]
    return {"deleted": True}


# =====================================================
# 6. REQUEST MODEL
# =====================================================

class StudentPreference(BaseModel):

    upload_id: str = Field(min_length=32, max_length=64)
    community: str

    preferred_districts: List[str] = Field(
        min_length=1
    )

    preferred_branch_codes: Optional[List[str]] = None

    all_branches: bool = False
    confirmed_counselling_stage: Optional[str] = Field(
        default=None,
        max_length=120,
    )
    confirmed_quota: Optional[str] = Field(
        default=None,
        max_length=120,
    )


class ExportChoice(BaseModel):
    college_code: str
    branch_code: str


class FinalChoicesExportRequest(BaseModel):
    upload_id: str = Field(min_length=32, max_length=64)
    community: str
    selected_districts: List[str] = Field(min_length=1)
    selected_branch_codes: List[str] = Field(min_length=1)
    choices: List[ExportChoice] = Field(min_length=1, max_length=5000)
    counselling_stage: str = Field(default="Not specified", max_length=120)
    matrix_quota: str = Field(default="Not specified", max_length=120)


# =====================================================
# 7. DATASET STATUS CHECK
# =====================================================

def check_dataset():

    if DATASET_ERROR:
        raise HTTPException(
            status_code=500,
            detail=f"Dataset error: {DATASET_ERROR}"
        )


# =====================================================
# 8. HEALTH CHECK API
# =====================================================

@app.get("/")
def home():

    return {
        "message": "Welcome to TNEA SmartPath API",
        "status": "running"
    }


@app.get("/health")
def health_check():

    check_dataset()

    return {
        "status": "healthy",
        "dataset_records": len(df)
    }


# =====================================================
# 9. GET AVAILABLE STUDENT OPTIONS
# =====================================================

@app.get("/api/options")
def get_options():

    check_dataset()

    districts = sorted(
        [
            value
            for value in df["district"].unique()
            if value
        ],
        key=str.casefold
    )

    branches = (
        df[
            (df["branch_code"] != "")
            & (df["branch_name"] != "")
        ][
            ["branch_code", "branch_name"]
        ]
        .drop_duplicates()
        .sort_values(
            ["branch_name", "branch_code"]
        )
    )

    branch_list = branches.to_dict(
        orient="records"
    )

    return {
        "communities": COMMUNITIES,
        "districts": districts,
        "branches": branch_list,
        "total_districts": len(districts),
        "total_branches": len(branch_list)
    }


# =====================================================
# 10. STUDENT RECOMMENDATION API
# =====================================================

@app.post("/api/recommendations")
def get_recommendations(
    preferences: StudentPreference
):
    session = get_upload_session(preferences.upload_id)
    upload_df = session["records"].copy()
    document = session["document"]

    community = preferences.community.strip().upper()
    available_communities = [
        value for value in COMMUNITIES if value.lower() in upload_df.columns
    ]
    if community not in available_communities:
        raise HTTPException(
            status_code=400,
            detail="Invalid community selected for this uploaded seat matrix.",
        )

    districts = [
        district.strip()
        for district in preferences.preferred_districts
        if district.strip()
    ]
    if not districts:
        raise HTTPException(
            status_code=400,
            detail="Select at least one district.",
        )

    available_districts = {
        district.casefold()
        for district in upload_df["district"].unique()
        if district
    }
    invalid_districts = [
        district for district in districts
        if district.casefold() not in available_districts
    ]
    if invalid_districts:
        raise HTTPException(
            status_code=400,
            detail={
                "message": "Some selected districts are not in this uploaded document.",
                "invalid_districts": invalid_districts,
            },
        )

    if preferences.all_branches:
        branch_codes = (
            upload_df.loc[upload_df["branch_code"] != "", "branch_code"]
            .drop_duplicates()
            .tolist()
        )
    else:
        branch_codes = list(dict.fromkeys(
            str(code).strip()
            for code in (preferences.preferred_branch_codes or [])
            if str(code).strip()
        ))
        if not branch_codes:
            raise HTTPException(
                status_code=400,
                detail="Select at least one branch or choose all_branches.",
            )

    valid_branch_codes = set(upload_df["branch_code"].unique())
    invalid_codes = [code for code in branch_codes if code not in valid_branch_codes]
    if invalid_codes:
        raise HTTPException(
            status_code=400,
            detail={
                "message": "Some selected branch codes are not in this uploaded document.",
                "invalid_codes": invalid_codes,
            },
        )

    context_values = {}
    for key, confirmation, label in [
        (
            "counselling_stage",
            preferences.confirmed_counselling_stage,
            "counselling stage",
        ),
        ("quota", preferences.confirmed_quota, "quota"),
    ]:
        context = document[key]
        if context["status"] == "confirmation_required":
            confirmed_value = (confirmation or "").strip()
            if not confirmed_value:
                if key == "counselling_stage":
                    context_values[key] = {
                        "value": "Not specified",
                        "status": "not_specified",
                        "source": "default",
                    }
                    continue
                raise HTTPException(
                    status_code=400,
                    detail=f"Confirm the {label} before generating recommendations.",
                )
            context_values[key] = {
                "value": None,
                "status": "student_confirmed",
                "source": "student",
                "confirmed_value": confirmed_value,
            }
        else:
            context_values[key] = context

    community_column = community.lower()
    result = upload_df[upload_df[community_column] > 0].copy()
    result = result[
        result["district"].str.casefold().isin(
            {district.casefold() for district in districts}
        )
    ].copy()
    result = result[result["branch_code"].isin(branch_codes)].copy()
    result = result.drop_duplicates(
        subset=["college_code", "branch_code"]
    )
    result = result.sort_values(
        by=[community_column, "college_name", "branch_name"],
        ascending=[False, True, True],
        kind="stable",
    ).reset_index(drop=True)
    result = result.rename(
        columns={community_column: "available_community_seats"}
    )
    result.insert(0, "priority", range(1, len(result) + 1))

    output_columns = [
        "priority",
        "college_code",
        "college_name",
        "district",
        "branch_code",
        "branch_name",
        "available_community_seats",
        "total",
    ]
    records = (
        result[output_columns]
        .rename(columns={"total": "total_seats"})
        .to_dict(orient="records")
    )

    return {
        "message": "Recommendations generated successfully",
        "upload_id": preferences.upload_id,
        "community": community,
        "selected_districts": districts,
        "selected_branch_codes": branch_codes,
        "counselling_stage": context_values["counselling_stage"],
        "quota": context_values["quota"],
        "total_recommendations": len(records),
        "recommendations": records,
    }


def prepare_export_rows(request: FinalChoicesExportRequest):
    session = get_upload_session(request.upload_id)
    records = session["records"].copy()
    community = request.community.strip().upper()
    community_column = community.lower()
    if community not in COMMUNITIES or community_column not in records.columns:
        raise HTTPException(status_code=400, detail="Invalid community for this uploaded matrix.")

    districts = {value.strip().casefold() for value in request.selected_districts if value.strip()}
    branch_codes = {str(value).strip() for value in request.selected_branch_codes if str(value).strip()}
    if not districts or not branch_codes:
        raise HTTPException(status_code=400, detail="Selected districts and branches are required.")

    eligible = records[
        (records[community_column] > 0)
        & records["district"].astype(str).str.casefold().isin(districts)
        & records["branch_code"].astype(str).isin(branch_codes)
    ].drop_duplicates(subset=["college_code", "branch_code"])
    eligible_by_choice = {
        (str(row["college_code"]).strip(), str(row["branch_code"]).strip()): row
        for _, row in eligible.iterrows()
    }

    rows = []
    seen = set()
    for priority, choice in enumerate(request.choices, start=1):
        key = (choice.college_code.strip(), choice.branch_code.strip())
        if key in seen or key not in eligible_by_choice:
            raise HTTPException(
                status_code=422,
                detail="An exported choice is duplicated or does not match this upload and preference set.",
            )
        seen.add(key)
        source = eligible_by_choice[key]
        rows.append({
            "priority": priority,
            "college_code": key[0],
            "college_name": str(source["college_name"]),
            "branch_code": key[1],
            "branch_name": str(source["branch_name"]),
            "district": str(source["district"]),
            "community": community,
            "available_community_seats": int(source[community_column]),
            "counselling_stage": request.counselling_stage.strip() or "Not specified",
            "matrix_quota": request.matrix_quota.strip() or "Not specified",
        })

    branch_names = {
        str(row["branch_code"]): str(row["branch_name"])
        for _, row in records[["branch_code", "branch_name"]].drop_duplicates().iterrows()
    }
    selected_branches = [
        f"{code} - {branch_names.get(str(code).strip(), '')}".strip(" -")
        for code in request.selected_branch_codes if str(code).strip()
    ]
    generated_at = datetime.now().astimezone()
    preferences = {
        "Selected community": community,
        "Selected districts": ", ".join(value.strip() for value in request.selected_districts),
        "Selected branches": ", ".join(selected_branches),
        "Counselling stage": request.counselling_stage.strip() or "Not specified",
        "Matrix quota": request.matrix_quota.strip() or "Not specified",
        "PDF filename": session["document"].get("filename", "Unknown"),
        "Generated date": generated_at.strftime("%d %b %Y, %I:%M %p %Z"),
    }
    return rows, preferences


@app.post("/api/exports/excel")
def export_final_choices_excel(request: FinalChoicesExportRequest):
    rows, preferences = prepare_export_rows(request)
    workbook = create_final_choices_workbook(rows, preferences)
    buffer = BytesIO()
    workbook.save(buffer)
    buffer.seek(0)
    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="tnea-smartpath-final-choices.xlsx"'},
    )


@app.post("/api/exports/pdf")
def export_final_choices_pdf(request: FinalChoicesExportRequest):
    rows, preferences = prepare_export_rows(request)
    buffer = create_final_choices_pdf(rows, preferences)
    return StreamingResponse(
        buffer,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="tnea-smartpath-final-choices.pdf"'},
    )
