import pandas as pd
import re
from pathlib import Path

# =========================================================
# TNEA MASTER COLLEGE DATABASE + SEAT MATRIX MATCHER
# =========================================================

BASE_DIR = Path(__file__).resolve().parent.parent

MASTER_FILE = BASE_DIR / "data" / "tnea data (1).xlsx"
SEAT_FILE = BASE_DIR / "output" / "tnea_2026_extracted.csv"

OUTPUT_DIR = BASE_DIR / "output"
OUTPUT_DIR.mkdir(exist_ok=True)

CLEAN_MASTER_FILE = OUTPUT_DIR / "tnea_master_colleges_cleaned.csv"
MATCHED_FILE = OUTPUT_DIR / "tnea_2026_with_master_districts.csv"
UNMATCHED_SEAT_FILE = OUTPUT_DIR / "unmatched_seat_matrix_colleges.csv"
MASTER_ONLY_FILE = OUTPUT_DIR / "master_colleges_not_in_seat_matrix.csv"
DUPLICATE_FILE = OUTPUT_DIR / "master_duplicate_codes_review.csv"
DISTRICT_REVIEW_FILE = OUTPUT_DIR / "master_district_review.csv"


# =========================================================
# 1. NORMALIZATION FUNCTIONS
# =========================================================

def normalize_code(value):
    """Treat college codes as identifiers, not numbers."""
    if pd.isna(value):
        return ""

    value = str(value).strip()

    if value.endswith(".0"):
        value = value[:-2]

    return value


def clean_text(value):
    if pd.isna(value):
        return ""

    value = str(value).replace("\n", " ")
    value = re.sub(r"\s+", " ", value)
    return value.strip()


def normalize_district(value):
    """Standardize common district spelling variations."""
    if pd.isna(value):
        return ""

    value = clean_text(value).upper()
    value = re.sub(r"[^A-Z\s]", " ", value)
    value = re.sub(r"\s+", " ", value).strip()

    aliases = {
        "CHENNAI": "Chennai",
        "MADRAS": "Chennai",

        "CHENGALPET": "Chengalpattu",
        "CHENGALPATTU": "Chengalpattu",
        "KANCHEEPURAM": "Kancheepuram",
        "KANCHIPURAM": "Kancheepuram",

        "THIRUVALLUR": "Tiruvallur",
        "TIRUVALLUR": "Tiruvallur",

        "TRICHIRAPPALLI": "Tiruchirappalli",
        "TIRUCHIRAPPALLI": "Tiruchirappalli",
        "TIRUCHIRAPALLI": "Tiruchirappalli",
        "TRICHY": "Tiruchirappalli",

        "TUTICORIN": "Thoothukudi",
        "THOOTHUKUDI": "Thoothukudi",

        "VILUPPURAM": "Villupuram",
        "VILLUPURAM": "Villupuram",

        "THIRUVANNAMALAI": "Tiruvannamalai",
        "TIRUVANNAMALAI": "Tiruvannamalai",

        "THIRUPATHUR": "Tirupattur",
        "TIRUPATTUR": "Tirupattur",

        "TIRUPPUR": "Tiruppur",
        "TIRUPUR": "Tiruppur",

        "SIVAGANGAI": "Sivaganga",
        "SIVAGANGA": "Sivaganga",

        "KANYAKUMARI": "Kanniyakumari",
        "KANNIYAKUMARI": "Kanniyakumari",

        "THIRUVARUR": "Tiruvarur",
        "TIRUVARUR": "Tiruvarur",

        "NAGAPATTINAM": "Nagapattinam",
        "NAGAPPATTINAM": "Nagapattinam",

        "CUDDALORE": "Cuddalore",
        "COIMBATORE": "Coimbatore",
        "SALEM": "Salem",
        "ERODE": "Erode",
        "NAMAKKAL": "Namakkal",
        "MADURAI": "Madurai",
        "DINDIGUL": "Dindigul",
        "THENI": "Theni",
        "KARUR": "Karur",
        "DHARMAPURI": "Dharmapuri",
        "KRISHNAGIRI": "Krishnagiri",
        "VELLORE": "Vellore",
        "RANIPET": "Ranipet",
        "KALLAKURICHI": "Kallakurichi",
        "ARIYALUR": "Ariyalur",
        "PERAMBALUR": "Perambalur",
        "PUDUKKOTTAI": "Pudukkottai",
        "THANJAVUR": "Thanjavur",
        "MAYILADUTHURAI": "Mayiladuthurai",
        "NAGAPATTINAM": "Nagapattinam",
        "RAMANATHAPURAM": "Ramanathapuram",
        "VIRUDHUNAGAR": "Virudhunagar",
        "TIRUNELVELI": "Tirunelveli",
        "TENKASI": "Tenkasi",
        "THE NILGIRIS": "The Nilgiris",
        "NILGIRIS": "The Nilgiris",
    }

    return aliases.get(value, value.title())


def first_nonempty(series):
    for value in series:
        value = clean_text(value)
        if value:
            return value
    return ""


# =========================================================
# 2. CHECK INPUT FILES
# =========================================================

print("\nChecking input files...")

if not MASTER_FILE.exists():
    raise FileNotFoundError(
        f"Master Excel file not found: {MASTER_FILE}\n"
        "Place 'tnea data (1).xlsx' inside the data folder."
    )

if not SEAT_FILE.exists():
    raise FileNotFoundError(
        f"Seat matrix CSV not found: {SEAT_FILE}"
    )


# =========================================================
# 3. LOAD MASTER EXCEL
# =========================================================

print("\nLoading master college database...")

master = pd.read_excel(
    MASTER_FILE,
    sheet_name="Self-Financing Colleges"
)

required_master_columns = [
    "College Code",
    "College Name & Address",
    "address",
    "District"
]

missing_columns = [
    col for col in required_master_columns
    if col not in master.columns
]

if missing_columns:
    raise ValueError(
        f"Missing columns in master Excel: {missing_columns}"
    )

master = master[required_master_columns].copy()

master = master.rename(columns={
    "College Code": "college_code",
    "College Name & Address": "college_name_master",
    "address": "address",
    "District": "district_original"
})

master["college_code"] = master["college_code"].apply(normalize_code)
master["college_name_master"] = master["college_name_master"].apply(clean_text)
master["address"] = master["address"].apply(clean_text)
master["district_original"] = master["district_original"].apply(clean_text)
master["district"] = master["district_original"].apply(normalize_district)

# Remove rows without a college code
master = master[master["college_code"] != ""].copy()

print("Master rows after removing blank codes:", len(master))
print("Unique master college codes:", master["college_code"].nunique())


# =========================================================
# 4. IDENTIFY DUPLICATE COLLEGE CODES
# =========================================================

print("\nChecking duplicate college codes...")

duplicate_rows = master[
    master.duplicated("college_code", keep=False)
].copy()

if not duplicate_rows.empty:
    duplicate_rows.to_csv(
        DUPLICATE_FILE,
        index=False,
        encoding="utf-8-sig"
    )
    print("Duplicate-code review saved:", DUPLICATE_FILE)
else:
    print("No duplicate college codes found.")

# Create one master record per college code.
# Prefer the first non-empty name, address and district.
clean_master = (
    master.groupby("college_code", as_index=False)
    .agg({
        "college_name_master": first_nonempty,
        "address": first_nonempty,
        "district": first_nonempty,
        "district_original": first_nonempty
    })
)

# Find codes whose duplicate rows contain more than one district.
district_conflicts = (
    master.groupby("college_code")["district"]
    .apply(lambda x: sorted(set(v for v in x if v)))
)

conflict_codes = district_conflicts[
    district_conflicts.apply(lambda values: len(values) > 1)
]

if not conflict_codes.empty:
    conflict_df = pd.DataFrame({
        "college_code": conflict_codes.index,
        "district_values": conflict_codes.apply(
            lambda values: " | ".join(values)
        ).values
    })
    conflict_df.to_csv(
        DISTRICT_REVIEW_FILE,
        index=False,
        encoding="utf-8-sig"
    )
    print("District conflicts need review:", len(conflict_df))
    print("District review saved:", DISTRICT_REVIEW_FILE)
else:
    print("No conflicting district values among duplicate codes.")


# =========================================================
# 5. LOAD EXTRACTED SEAT MATRIX
# =========================================================

print("\nLoading extracted seat matrix...")

seat = pd.read_csv(
    SEAT_FILE,
    dtype={"college_code": "string"},
    encoding="utf-8-sig"
)

required_seat_columns = [
    "college_code",
    "college_name",
    "branch_code",
    "branch_name"
]

missing_seat_columns = [
    col for col in required_seat_columns
    if col not in seat.columns
]

if missing_seat_columns:
    raise ValueError(
        f"Missing columns in seat matrix: {missing_seat_columns}"
    )

seat["college_code"] = seat["college_code"].apply(normalize_code)
seat["college_name"] = seat["college_name"].apply(clean_text)

print("Seat-matrix branch records:", len(seat))
print(
    "Unique seat-matrix college codes:",
    seat["college_code"].nunique()
)


# =========================================================
# 6. MATCH USING COLLEGE CODE
# =========================================================

print("\nMatching seat matrix with master database...")

matched = seat.merge(
    clean_master[
        [
            "college_code",
            "college_name_master",
            "address",
            "district",
            "district_original"
        ]
    ],
    on="college_code",
    how="left",
    validate="many_to_one",
    indicator=True
)

matched["master_match_status"] = matched["_merge"].map({
    "both": "MATCHED",
    "left_only": "NOT_FOUND_IN_MASTER"
})

matched = matched.drop(columns=["_merge"])


# =========================================================
# 7. CREATE UNMATCHED SEAT-MATRIX COLLEGE REPORT
# =========================================================

seat_codes = set(seat["college_code"].dropna())
master_codes = set(clean_master["college_code"].dropna())

unmatched_seat_codes = seat_codes - master_codes

unmatched_seat = (
    seat[seat["college_code"].isin(unmatched_seat_codes)]
    [["college_code", "college_name"]]
    .drop_duplicates()
    .sort_values("college_code")
)

unmatched_seat.to_csv(
    UNMATCHED_SEAT_FILE,
    index=False,
    encoding="utf-8-sig"
)


# =========================================================
# 8. CREATE MASTER-ONLY COLLEGE REPORT
# =========================================================

master_only_codes = master_codes - seat_codes

master_only = clean_master[
    clean_master["college_code"].isin(master_only_codes)
].copy()

master_only = master_only.sort_values("college_code")

master_only.to_csv(
    MASTER_ONLY_FILE,
    index=False,
    encoding="utf-8-sig"
)


# =========================================================
# 9. SAVE CLEAN MASTER DATABASE
# =========================================================

clean_master = clean_master.sort_values("college_code")

clean_master.to_csv(
    CLEAN_MASTER_FILE,
    index=False,
    encoding="utf-8-sig"
)


# =========================================================
# 10. SAVE MATCHED FINAL DATASET
# =========================================================

matched.to_csv(
    MATCHED_FILE,
    index=False,
    encoding="utf-8-sig"
)


# =========================================================
# 11. FINAL SUMMARY
# =========================================================

total_master = len(clean_master)
total_seat_colleges = len(seat_codes)
matched_colleges = len(seat_codes & master_codes)

print("\n" + "=" * 55)
print("       TNEA MASTER DATABASE MATCHING REPORT")
print("=" * 55)

print("Master Excel rows after blank-code removal:", len(master))
print("Unique master colleges:", total_master)
print("Unique seat-matrix colleges:", total_seat_colleges)

print("-" * 55)

print("Matched college codes:", matched_colleges)
print("Seat-matrix colleges not in master:", len(unmatched_seat_codes))
print("Master colleges not in seat matrix:", len(master_only_codes))

if total_seat_colleges:
    coverage = matched_colleges / total_seat_colleges * 100
    print(f"Seat-matrix matching coverage: {coverage:.2f}%")

print("-" * 55)

print("Total branch records:", len(matched))
print(
    "Branch records with master district:",
    matched["district"].notna().sum()
)
print(
    "Branch records without master district:",
    matched["district"].isna().sum()
)

print("\nGenerated files:")
print(CLEAN_MASTER_FILE)
print(MATCHED_FILE)
print(UNMATCHED_SEAT_FILE)
print(MASTER_ONLY_FILE)
print(DUPLICATE_FILE)
print(DISTRICT_REVIEW_FILE)

print("\nMaster database matching completed!")
