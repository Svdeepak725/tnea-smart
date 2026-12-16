from pathlib import Path

import pandas as pd


BASE_DIR = Path(__file__).resolve().parent.parent
INPUT_PATH = BASE_DIR / "output" / "tnea_2026_extracted.csv"
OUTPUT_DIR = BASE_DIR / "output"
REPORT_PATH = OUTPUT_DIR / "validation_report.csv"

COMMUNITIES = ["oc", "bc", "bcm", "mbc", "sc", "sca", "st"]
REQUIRED_COLUMNS = [
    "college_code",
    "college_name",
    "branch_code",
    "branch_name",
    *COMMUNITIES,
    "total",
]


def validate_seat_matrix(df):
    normalized = df.copy()
    normalized.columns = [str(column).strip().lower() for column in normalized.columns]
    normalized = normalized.rename(columns={"total": "total"})

    missing_columns = [
        column for column in REQUIRED_COLUMNS
        if column not in normalized.columns
    ]
    checks = {}
    errors = []
    warnings = []

    checks["required_columns"] = {
        "passed": not missing_columns,
        "missing": missing_columns,
    }
    if missing_columns:
        errors.append(f"Missing required columns: {', '.join(missing_columns)}.")
        return {"valid": False, "status": "invalid", "errors": errors, "warnings": warnings, "checks": checks}

    text_columns = ["college_code", "college_name", "branch_code", "branch_name"]
    for column in text_columns:
        normalized[column] = normalized[column].fillna("").astype(str).str.strip()

    invalid_college_codes = int(
        (~normalized["college_code"].str.fullmatch(r"\d+")).sum()
    )
    missing_values = {
        column: int((normalized[column] == "").sum())
        for column in text_columns
    }
    checks["college_codes"] = {
        "passed": invalid_college_codes == 0,
        "invalid_count": invalid_college_codes,
    }
    checks["required_text_values"] = {
        "passed": not any(missing_values.values()),
        "missing_by_column": missing_values,
    }
    if invalid_college_codes:
        errors.append(f"{invalid_college_codes} college codes are not numeric.")
    if any(missing_values.values()):
        errors.append("College and branch codes/names must not be blank.")

    seat_columns = [*COMMUNITIES, "total"]
    numeric = normalized[seat_columns].apply(pd.to_numeric, errors="coerce")
    invalid_seat_values = int(numeric.isna().sum().sum())
    negative_seat_values = int((numeric < 0).sum().sum())
    fractional_seat_values = int(((numeric % 1) != 0).sum().sum())
    checks["seat_counts"] = {
        "passed": invalid_seat_values == 0 and negative_seat_values == 0 and fractional_seat_values == 0,
        "invalid_count": invalid_seat_values,
        "negative_count": negative_seat_values,
        "fractional_count": fractional_seat_values,
    }
    if invalid_seat_values:
        errors.append(f"{invalid_seat_values} seat counts are not valid numbers.")
    if negative_seat_values:
        errors.append(f"{negative_seat_values} seat counts are negative.")
    if fractional_seat_values:
        errors.append(f"{fractional_seat_values} seat counts are not whole numbers.")

    duplicate_count = int(
        normalized.duplicated(subset=["college_code", "branch_code"]).sum()
    )
    checks["unique_college_branch_pairs"] = {
        "passed": duplicate_count == 0,
        "duplicate_count": duplicate_count,
    }
    if duplicate_count:
        errors.append(f"{duplicate_count} duplicate college/branch rows were found.")

    if invalid_seat_values == 0:
        calculated_total = numeric[COMMUNITIES].sum(axis=1)
        mismatch_count = int((calculated_total != numeric["total"]).sum())
    else:
        mismatch_count = 0
    checks["total_seats"] = {
        "passed": mismatch_count == 0 and invalid_seat_values == 0,
        "mismatch_count": mismatch_count,
    }
    if mismatch_count:
        errors.append(f"{mismatch_count} rows have totals that do not match community seats.")

    college_name_variants = int(
        (normalized.groupby("college_code")["college_name"].nunique() > 1).sum()
    )
    if college_name_variants:
        warnings.append(
            f"{college_name_variants} college codes have inconsistent college names."
        )

    is_valid = not errors and not normalized.empty
    if normalized.empty:
        errors.append("No seat-matrix records were extracted.")
    return {
        "valid": is_valid,
        "status": "valid" if is_valid else "invalid",
        "errors": errors,
        "warnings": warnings,
        "checks": checks,
    }


def main():
    if not INPUT_PATH.exists():
        raise FileNotFoundError(f"Extracted CSV not found: {INPUT_PATH}")

    df = pd.read_csv(INPUT_PATH, dtype={"college_code": "string"})
    validation = validate_seat_matrix(df)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    report_rows = [
        {
            "validation": name,
            "issue_count": int(details.get("invalid_count", details.get("negative_count", details.get("mismatch_count", details.get("duplicate_count", 0))))),
            "status": "PASS" if details["passed"] else "FAIL",
        }
        for name, details in validation["checks"].items()
        if "passed" in details
    ]
    pd.DataFrame(report_rows).to_csv(REPORT_PATH, index=False)

    print("\n========== VALIDATION REPORT ==========")
    print(pd.DataFrame(report_rows).to_string(index=False))
    print("\nValidation status:", validation["status"].upper())
    if validation["errors"]:
        print("Errors:", "; ".join(validation["errors"]))
    if validation["warnings"]:
        print("Warnings:", "; ".join(validation["warnings"]))
    print("Report saved:", REPORT_PATH)


if __name__ == "__main__":
    main()
