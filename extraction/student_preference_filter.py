
import pandas as pd
from pathlib import Path

# =========================================================
# TNEA SMARTPATH - DYNAMIC STUDENT PREFERENCE FILTER
# =========================================================

BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = BASE_DIR / "output"

POSSIBLE_FILES = [
    "tnea_2026_with_master_districts_updated.csv",
    "tnea_2026_with_master_districts.csv",
    "tnea_2026_with_districts.csv",
    "tnea_2026_with_districts_updated.csv"
]

OUTPUT_FILE = OUTPUT_DIR / "student_recommendations.csv"

COMMUNITIES = ["OC", "BC", "BCM", "MBC", "SC", "SCA", "ST"]


# =========================================================
# 1. FIND DATASET
# =========================================================

def find_dataset():

    print("\nSearching for TNEA dataset...")

    for filename in POSSIBLE_FILES:

        path = OUTPUT_DIR / filename

        if path.exists():
            print("Dataset found:", filename)
            return path

    print("\nAvailable CSV files:")

    for file in OUTPUT_DIR.glob("*.csv"):
        print("-", file.name)

    raise FileNotFoundError(
        "District-mapped TNEA dataset not found."
    )


# =========================================================
# 2. LOAD DATASET
# =========================================================

def load_dataset():

    input_file = find_dataset()

    print("\nLoading TNEA dataset...")

    df = pd.read_csv(
        input_file,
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
        col for col in required_columns
        if col not in df.columns
    ]

    if missing:
        raise ValueError(
            f"Missing required columns: {missing}"
        )

    # Check community columns
    for community in COMMUNITIES:

        if community.lower() not in df.columns:
            raise ValueError(
                f"Missing community column: {community}"
            )

    print("Dataset loaded successfully!")
    print("Total branch records:", len(df))

    return df


# =========================================================
# 3. CLEAN DATASET
# =========================================================

def clean_dataset(df):

    df = df.copy()

    text_columns = [
        "college_code",
        "college_name",
        "branch_code",
        "branch_name",
        "district"
    ]

    for col in text_columns:

        df[col] = (
            df[col]
            .fillna("")
            .astype(str)
            .str.strip()
        )

    seat_columns = [
        community.lower()
        for community in COMMUNITIES
    ]

    if "total" in df.columns:
        seat_columns.append("total")

    for col in seat_columns:

        df[col] = pd.to_numeric(
            df[col],
            errors="coerce"
        ).fillna(0)

    return df


# =========================================================
# 4. GET COMMUNITY
# =========================================================

def get_community():

    print("\n========== SELECT COMMUNITY ==========")

    for community in COMMUNITIES:
        print("-", community)

    while True:

        selected = input(
            "\nEnter your community: "
        ).strip().upper()

        if selected in COMMUNITIES:
            return selected

        print("Invalid community. Please try again.")


# =========================================================
# 5. GET AVAILABLE DISTRICTS
# =========================================================

def get_districts(df):

    districts = sorted(
        df.loc[
            df["district"] != "",
            "district"
        ].drop_duplicates().tolist(),
        key=str.casefold
    )

    if not districts:
        raise ValueError(
            "No district information found in dataset."
        )

    print("\n========== AVAILABLE DISTRICTS ==========")

    for index, district in enumerate(districts, start=1):

        print(f"{index}. {district}")

    print("\nEnter district numbers separated by commas.")
    print("Example: 1,2,5")

    while True:

        user_input = input(
            "\nSelect preferred districts: "
        ).strip()

        selected = []
        invalid = []

        for value in user_input.split(","):

            value = value.strip()

            if value.isdigit():

                index = int(value) - 1

                if 0 <= index < len(districts):
                    selected.append(districts[index])
                else:
                    invalid.append(value)

            else:

                matches = [
                    d for d in districts
                    if d.casefold() == value.casefold()
                ]

                if matches:
                    selected.extend(matches)
                else:
                    invalid.append(value)

        selected = list(dict.fromkeys(selected))

        if selected and not invalid:

            print("\nSelected districts:")

            for district in selected:
                print("-", district)

            return selected

        print("Invalid selections:", invalid)


# =========================================================
# 6. GET ALL BRANCHES FROM THE DATASET
# =========================================================

def get_available_branches(df):

    print("\nPreparing available engineering branches...")

    # IMPORTANT:
    # Do not filter branches by community here.
    # Display every branch present in the uploaded seat matrix.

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
        .reset_index(drop=True)
    )

    if branches.empty:
        raise ValueError(
            "No engineering branches found."
        )

    print(
        "Total unique branch options:",
        len(branches)
    )

    return branches


# =========================================================
# 7. STUDENT SELECTS PREFERRED BRANCHES
# =========================================================

def get_preferred_branches(branches):

    print("\n========== AVAILABLE ENGINEERING BRANCHES ==========")

    for index, branch in branches.iterrows():

        print(
            f"{index + 1}. "
            f"{branch['branch_code']} - "
            f"{branch['branch_name']}"
        )

    print("\nTotal branches:", len(branches))

    print("\nSelection instructions:")
    print("1. Enter branch numbers separated by commas.")
    print("2. Enter ALL to select every branch.")

    while True:

        user_input = input(
            "\nSelect preferred branches: "
        ).strip()

        # Select all branches
        if user_input.upper() == "ALL":

            selected_codes = (
                branches["branch_code"]
                .drop_duplicates()
                .tolist()
            )

            print("All available branches selected.")

            return selected_codes

        selected_codes = []
        invalid = []

        for value in user_input.split(","):

            value = value.strip()

            if not value.isdigit():

                invalid.append(value)
                continue

            index = int(value) - 1

            if 0 <= index < len(branches):

                code = branches.iloc[index]["branch_code"]

                selected_codes.append(code)

            else:
                invalid.append(value)

        selected_codes = list(
            dict.fromkeys(selected_codes)
        )

        if selected_codes and not invalid:

            print("\nSelected branch codes:")

            for code in selected_codes:
                print("-", code)

            return selected_codes

        print("Invalid branch selections:", invalid)
        print("Try again or enter ALL.")


# =========================================================
# 8. FILTER BY COMMUNITY
# =========================================================

def filter_by_community(df, community):

    print("\nStep 1: Filtering by community...")

    column = community.lower()

    filtered = df[
        df[column] > 0
    ].copy()

    print(
        "Records with available community seats:",
        len(filtered)
    )

    return filtered


# =========================================================
# 9. FILTER BY DISTRICT
# =========================================================

def filter_by_district(df, districts):

    print("\nStep 2: Filtering by district...")

    selected = {
        district.casefold()
        for district in districts
    }

    filtered = df[
        df["district"].str.casefold().isin(selected)
    ].copy()

    print(
        "Records after district filtering:",
        len(filtered)
    )

    return filtered


# =========================================================
# 10. FILTER BY BRANCH
# =========================================================

def filter_by_branch(df, branch_codes):

    print("\nStep 3: Filtering by selected branches...")

    filtered = df[
        df["branch_code"].isin(branch_codes)
    ].copy()

    print(
        "Records after branch filtering:",
        len(filtered)
    )

    return filtered


# =========================================================
# 11. REMOVE DUPLICATES
# =========================================================

def remove_duplicates(df):

    return df.drop_duplicates(
        subset=[
            "college_code",
            "branch_code"
        ]
    ).copy()


# =========================================================
# 12. SORT RECOMMENDATIONS
# =========================================================

def sort_recommendations(df, community):

    print("\nStep 4: Sorting recommendations...")

    column = community.lower()

    result = df.sort_values(
        by=[
            column,
            "college_name",
            "branch_name"
        ],
        ascending=[
            False,
            True,
            True
        ],
        kind="stable"
    ).reset_index(drop=True)

    result = result.rename(
        columns={
            column: "available_community_seats"
        }
    )

    result.insert(
        0,
        "priority",
        range(1, len(result) + 1)
    )

    return result


# =========================================================
# 13. SAVE RECOMMENDATIONS
# =========================================================

def save_recommendations(result):

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    result.to_csv(
        OUTPUT_FILE,
        index=False,
        encoding="utf-8-sig"
    )

    print("\n========== OUTPUT SUMMARY ==========")

    print("Total recommendations:", len(result))

    if not result.empty:

        print(
            "Unique colleges:",
            result["college_code"].nunique()
        )

        print(
            "Unique branches:",
            result["branch_code"].nunique()
        )

        display_columns = [
            "priority",
            "college_code",
            "college_name",
            "branch_code",
            "branch_name",
            "district",
            "available_community_seats"
        ]

        print("\nTop 10 recommendations:")

        print(
            result[display_columns]
            .head(10)
            .to_string(index=False)
        )

    else:

        print(
            "No matching colleges found for these preferences."
        )

    print("\nCSV saved successfully:")
    print(OUTPUT_FILE)


# =========================================================
# 14. MAIN PROGRAM
# =========================================================

def main():

    print("=" * 55)
    print("             TNEA SMARTPATH")
    print("     DYNAMIC STUDENT PREFERENCE FILTER")
    print("=" * 55)

    # Load data
    df = load_dataset()

    # Clean data
    df = clean_dataset(df)

    # Collect student preferences
    community = get_community()

    preferred_districts = get_districts(df)

    # Display every branch from uploaded seat matrix
    available_branches = get_available_branches(df)

    # Student selects branches
    preferred_branch_codes = get_preferred_branches(
        available_branches
    )

    print("\n========== STUDENT PREFERENCES ==========")

    print("Community:", community)
    print("Districts:", preferred_districts)
    print("Branch codes:", preferred_branch_codes)

    # Apply filters
    result = filter_by_community(
        df,
        community
    )

    result = filter_by_district(
        result,
        preferred_districts
    )

    result = filter_by_branch(
        result,
        preferred_branch_codes
    )

    # Remove duplicates
    result = remove_duplicates(result)

    # Sort
    result = sort_recommendations(
        result,
        community
    )

    # Save
    save_recommendations(result)

    print("\nTNEA SmartPath filtering completed!")


# =========================================================
# 15. PROGRAM ENTRY POINT
# =========================================================

if __name__ == "__main__":
    main()
