import re
from pathlib import Path

import pandas as pd
import pdfplumber


BASE_DIR = Path(__file__).resolve().parent.parent
PDF_PATH = BASE_DIR / "data" / "seat_matrix.pdf"
OUTPUT_DIR = BASE_DIR / "output"
CSV_PATH = OUTPUT_DIR / "tnea_2026_extracted.csv"
ISSUES_PATH = OUTPUT_DIR / "extraction_issues.csv"

COLUMNS = [
    "college_code",
    "college_name",
    "branch_code",
    "branch_name",
    "OC",
    "BC",
    "BCM",
    "MBC",
    "SC",
    "SCA",
    "ST",
    "TOTAL",
]
CONTEXT_MARKERS = re.compile(
    r"round|phase|stage|7\.5|government school|general academic|quota",
    re.IGNORECASE,
)
MAX_PDF_PAGES = 2000


def clean_text(value):
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()


def process_row(row, page_number):
    if not row or len(row) != 12:
        return None, "Incorrect number of columns"

    cleaned = [clean_text(value) for value in row]
    if "COLLEGE" in cleaned[0].upper():
        return None, "Header row"
    if not cleaned[0].isdigit():
        return None, "Invalid college code"
    branch_code = re.sub(r"^-\s+", "", cleaned[2]).strip()
    if not branch_code:
        return None, "Missing branch code"
    if not re.fullmatch(r"[A-Za-z0-9]{1,8}", branch_code):
        return None, "Invalid branch code"
    if not cleaned[1] or not cleaned[3]:
        return None, "Missing college or branch name"

    try:
        seat_values = [int(value) for value in cleaned[4:]]
    except (ValueError, TypeError):
        return None, "Invalid seat count"

    record = {
        "college_code": cleaned[0],
        "college_name": cleaned[1],
        "branch_code": branch_code,
        "branch_name": cleaned[3],
        "OC": seat_values[0],
        "BC": seat_values[1],
        "BCM": seat_values[2],
        "MBC": seat_values[3],
        "SC": seat_values[4],
        "SCA": seat_values[5],
        "ST": seat_values[6],
        "TOTAL": seat_values[7],
        "source_page": page_number,
    }
    return record, None


def extract_pdf_records(pdf_path):
    records = []
    issues = []
    context_lines = set()

    with pdfplumber.open(pdf_path) as pdf:
        page_count = len(pdf.pages)
        if page_count == 0:
            raise ValueError("The PDF contains no pages.")
        if page_count > MAX_PDF_PAGES:
            raise ValueError(
                f"The PDF has {page_count} pages; the maximum supported is "
                f"{MAX_PDF_PAGES}."
            )

        for page_number, page in enumerate(pdf.pages, start=1):
            page_text = page.extract_text() or ""
            text_lines = page_text.splitlines()

            if page_number <= 5:
                context_lines.update(
                    clean_text(line) for line in text_lines[:12] if clean_text(line)
                )
            context_lines.update(
                clean_text(line)
                for line in text_lines
                if clean_text(line) and CONTEXT_MARKERS.search(line)
            )

            try:
                tables = page.extract_tables() or []
                for table in tables:
                    for row in table:
                        record, error = process_row(row, page_number)
                        if record:
                            records.append(record)
                        elif error != "Header row":
                            issues.append({
                                "page": page_number,
                                "reason": error,
                            })
            except Exception as error:
                issues.append({
                    "page": page_number,
                    "reason": f"Table extraction failed: {error}",
                })

    data = pd.DataFrame(records, columns=COLUMNS + ["source_page"])
    summary = {
        "pages": page_count,
        "rows_extracted": len(records),
        "rows_skipped": len(issues),
        "issue_samples": issues[:10],
        "context_text": "\n".join(sorted(context_lines)),
    }
    return data, summary


def main():
    if not PDF_PATH.exists():
        raise FileNotFoundError(f"PDF file not found: {PDF_PATH}")

    df, summary = extract_pdf_records(PDF_PATH)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    issues = pd.DataFrame(summary["issue_samples"])
    if not df.empty:
        communities = ["OC", "BC", "BCM", "MBC", "SC", "SCA", "ST"]
        df["calculated_total"] = df[communities].sum(axis=1)
        df["total_matches"] = df["calculated_total"] == df["TOTAL"]

    df.to_csv(CSV_PATH, index=False)
    issues.to_csv(ISSUES_PATH, index=False)

    print("\n========== EXTRACTION REPORT ==========")
    print("Total PDF pages:", summary["pages"])
    print("Successfully extracted records:", summary["rows_extracted"])
    print("Rows needing inspection:", summary["rows_skipped"])
    if not df.empty:
        print("Rows with matching seat totals:", int(df["total_matches"].sum()))
        print("Rows with mismatched seat totals:", int((~df["total_matches"]).sum()))
        print(
            "Duplicate college-branch records:",
            int(df.duplicated(subset=["college_code", "branch_code"]).sum()),
        )
    print("\nExtracted data saved:", CSV_PATH)
    print("Extraction issues saved:", ISSUES_PATH)


if __name__ == "__main__":
    main()
