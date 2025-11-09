<<<<<<< HEAD
﻿

import os
import re
import warnings
import webbrowser
from datetime import datetime

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


RAW_PATH = os.path.join("data", "raw", "listings_airbnb.csv")
OUT_CLEAN = os.path.join("data", "processed", "Cleaned_Airbnb.csv")

# Optional bonus profiling report
GENERATE_PROFILE = True  # set True to generate ydata-profiling HTML
PROFILE_OUT = os.path.join("reports", "airbnb_profile.html")
PROFILE_SAMPLE_MAX = 15000  # cap rows for profiling to avoid heavy memory

REFERENCE_DATE = pd.to_datetime("2025-01-01")
RANDOM_STATE = 42

# Silence only FutureWarnings (we still want real warnings/errors)
warnings.simplefilter("ignore", FutureWarning)


def ensure_dirs():
    for p in ["data/raw", "data/processed", "src", "reports"]:
        os.makedirs(p, exist_ok=True)

def to_snake(name: str) -> str:
    name = name.strip()
    name = re.sub(r"[^\w\s]", "", name)
    name = re.sub(r"\s+", "_", name)
    return name.lower()

def standardize_columns(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = [to_snake(c) for c in df.columns]
    return df

def coerce_numeric(df, cols):
    df = df.copy()
    for c in cols:
        if c in df.columns:
            df[c] = (
                df[c].astype(str)
                .str.replace(",", "", regex=False)
                .str.replace("$", "", regex=False)
                .str.strip()
            )
            df[c] = pd.to_numeric(df[c], errors="coerce")
    return df

def normalize_categoricals(df, cols):
    df = df.copy()
    for c in cols:
        if c in df.columns:
            df[c] = df[c].astype(str).str.strip()
    return df

def iqr_cap(df, cols, whisker=1.5):
    df = df.copy()
    for c in cols:
        if c in df.columns:
            s = df[c].astype(float)
            q1, q3 = s.quantile(0.25), s.quantile(0.75)
            iqr = q3 - q1
            low, high = q1 - whisker * iqr, q3 + whisker * iqr
            df[c] = s.clip(lower=low, upper=high)
    return df

def engineer_features(df):
    df = df.copy()
    # last_review-derived days
    if "last_review" in df.columns:
        df["last_review_dt"] = pd.to_datetime(df["last_review"], errors="coerce")
        df["days_since_last_review"] = (REFERENCE_DATE - df["last_review_dt"]).dt.days
        # for rows with no review date, set to the max observed (meaning "long time ago")
        df["days_since_last_review"] = df["days_since_last_review"].fillna(
            df["days_since_last_review"].max()
        )
    # room_type → entire place
    if "room_type" in df.columns:
        df["is_entire_place"] = (df["room_type"].str.lower() == "entire home/apt").astype(int)
    # host_identity_verified → proxy flag
    if "host_identity_verified" in df.columns:
        df["is_superhost_verified"] = (
            df["host_identity_verified"]
            .astype(str)
            .str.lower()
            .isin(["t", "true", "yes", "y"])
            .astype(int)
        )
    # price_per_review
    if "price" in df.columns and "number_of_reviews" in df.columns:
        df["price_per_review"] = df["price"] / (df["number_of_reviews"].fillna(0) + 1)
    # review_intensity (annualized)
    if "reviews_per_month" in df.columns:
        df["review_intensity"] = df["reviews_per_month"].astype(float).fillna(0) * 12.0
    # area buckets for rough locality
    if "lat" in df.columns and "long" in df.columns:
        df["lat_bucket"] = df["lat"].round(2)
        df["long_bucket"] = df["long"].round(2)
    return df

def make_ohe():
    """
    Returns an OneHotEncoder that works across sklearn versions:
      - ≥1.2: uses sparse_output
      - ≤1.1: uses sparse
    """
    try:
        return OneHotEncoder(handle_unknown="ignore", sparse_output=False)
    except TypeError:
        return OneHotEncoder(handle_unknown="ignore", sparse=False)


def main():
    ensure_dirs()
    assert os.path.exists(RAW_PATH), f"Input CSV not found at {RAW_PATH}"

    # Part A: Audit & initial fixes
    df = pd.read_csv(RAW_PATH, low_memory=False)
    df = standardize_columns(df)

    candidate_numeric = [
        "price", "service_fee", "minimum_nights", "number_of_reviews", "reviews_per_month",
        "review_rate_number", "calculated_host_listings_count", "availability_365",
        "lat", "long", "price_clean", "price_dirty"
    ]
    df = coerce_numeric(df, [c for c in candidate_numeric if c in df.columns])

    df = normalize_categoricals(
        df,
        [c for c in ["room_type", "neighbourhood_group", "neighbourhood", "host_identity_verified"]
         if c in df.columns]
    )

    if "id" in df.columns:
        before = len(df)
        df = df.drop_duplicates(subset=["id"], keep="first")
        after = len(df)
        print(f"Removed {before - after} duplicate rows by id.")
    else:
        before = len(df)
        df = df.drop_duplicates(keep="first")
        after = len(df)
        print(f"Removed {before - after} exact duplicate rows.")

    #  Part B: Outliers via IQR capping
    outlier_cols = [c for c in ["price", "service_fee", "reviews_per_month", "review_rate_number"] if c in df.columns]
    df = iqr_cap(df, outlier_cols, whisker=1.5)

    # Part C: Feature engineering
    df = engineer_features(df)

    #  Part D: Encoding & Scaling (fit only)
    num_features = [c for c in [
        "price", "service_fee", "minimum_nights", "number_of_reviews", "reviews_per_month",
        "review_rate_number", "calculated_host_listings_count", "availability_365",
        "days_since_last_review", "price_per_review", "review_intensity", "lat", "long"
    ] if c in df.columns]

    cat_features = [c for c in ["room_type", "neighbourhood_group"] if c in df.columns]

    numeric_transformer = Pipeline(steps=[
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler())
    ])
    categorical_transformer = Pipeline(steps=[
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("onehot", make_ohe())
    ])

    preprocessor = ColumnTransformer(
        transformers=[
            ("num", numeric_transformer, num_features),
            ("cat", categorical_transformer, cat_features),
        ],
        remainder="drop"
    )

    #  Save a human-readable clean CSV (with basic imputation)
    df_out = df.copy()
    for c in df_out.columns:
        if df_out[c].dtype.kind in "biufc":
            df_out[c] = df_out[c].fillna(df_out[c].median())
        else:
            if df_out[c].dropna().size:
                mode_val = df_out[c].mode(dropna=True).iloc[0]
            else:
                mode_val = "Unknown"
            df_out[c] = df_out[c].fillna(mode_val)
            # make pandas infer best dtype (avoids the FutureWarning you saw)
            df_out[c] = df_out[c].infer_objects(copy=False)

    os.makedirs(os.path.dirname(OUT_CLEAN), exist_ok=True)
    df_out.to_csv(OUT_CLEAN, index=False)
    print(f"Saved cleaned dataset to: {OUT_CLEAN}")
    print(f"Final shape: {df_out.shape}")

    # Fit the transformer (not persisted; just to validate)
    if num_features or cat_features:
        _ = preprocessor.fit_transform(df[num_features + cat_features])
        print("Preprocessor fitted for modeling readiness (not persisted).")

    #  This is bonus: ydata-profiling report
    if GENERATE_PROFILE:
        try:
            from ydata_profiling import ProfileReport
            # read the saved clean CSV (or use df_out directly)
            prof_df = df_out
            if len(prof_df) > PROFILE_SAMPLE_MAX:
                prof_df = prof_df.sample(PROFILE_SAMPLE_MAX, random_state=RANDOM_STATE)
            os.makedirs(os.path.dirname(PROFILE_OUT), exist_ok=True)
            profile = ProfileReport(
                prof_df,
                title="Airbnb Cleaned Dataset – Profiling Report",
                explorative=True
            )
            profile.to_file(PROFILE_OUT)
            print(f"Saved profiling report to: {PROFILE_OUT}")


            try:
                webbrowser.open(f"file://{os.path.abspath(PROFILE_OUT)}")
            except Exception:
                pass
        except ImportError:
            print("ydata-profiling is not installed. Install it with:")
            print("  pip install ydata-profiling")
        except Exception as e:
            print(f"Could not generate profiling report: {e}")

if __name__ == "__main__":
    main()
=======
﻿"""
Assignment 2 – Data Wrangling Pipeline (Robust Version)
Run from project root:
    python assignment2_solution.py
or
    python src/assignment2_solution.py

Outputs:
  - data/processed/Cleaned_Airbnb.csv
  - (optional) reports/airbnb_profile.html
"""

import os
import re
import warnings
import webbrowser
from datetime import datetime

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

# -----------------------------
# Config
# -----------------------------
RAW_PATH = os.path.join("data", "raw", "listings_airbnb.csv")
OUT_CLEAN = os.path.join("data", "processed", "Cleaned_Airbnb.csv")

# Optional bonus profiling report
GENERATE_PROFILE = True  # set True to generate ydata-profiling HTML
PROFILE_OUT = os.path.join("reports", "airbnb_profile.html")
PROFILE_SAMPLE_MAX = 15000  # cap rows for profiling to avoid heavy memory

REFERENCE_DATE = pd.to_datetime("2025-01-01")
RANDOM_STATE = 42

# Silence only FutureWarnings (we still want real warnings/errors)
warnings.simplefilter("ignore", FutureWarning)

# -----------------------------
# Small utilities
# -----------------------------
def ensure_dirs():
    for p in ["data/raw", "data/processed", "src", "reports"]:
        os.makedirs(p, exist_ok=True)

def to_snake(name: str) -> str:
    name = name.strip()
    name = re.sub(r"[^\w\s]", "", name)
    name = re.sub(r"\s+", "_", name)
    return name.lower()

def standardize_columns(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = [to_snake(c) for c in df.columns]
    return df

def coerce_numeric(df, cols):
    df = df.copy()
    for c in cols:
        if c in df.columns:
            df[c] = (
                df[c].astype(str)
                .str.replace(",", "", regex=False)
                .str.replace("$", "", regex=False)
                .str.strip()
            )
            df[c] = pd.to_numeric(df[c], errors="coerce")
    return df

def normalize_categoricals(df, cols):
    df = df.copy()
    for c in cols:
        if c in df.columns:
            df[c] = df[c].astype(str).str.strip()
    return df

def iqr_cap(df, cols, whisker=1.5):
    df = df.copy()
    for c in cols:
        if c in df.columns:
            s = df[c].astype(float)
            q1, q3 = s.quantile(0.25), s.quantile(0.75)
            iqr = q3 - q1
            low, high = q1 - whisker * iqr, q3 + whisker * iqr
            df[c] = s.clip(lower=low, upper=high)
    return df

def engineer_features(df):
    df = df.copy()
    # last_review-derived days
    if "last_review" in df.columns:
        df["last_review_dt"] = pd.to_datetime(df["last_review"], errors="coerce")
        df["days_since_last_review"] = (REFERENCE_DATE - df["last_review_dt"]).dt.days
        # for rows with no review date, set to the max observed (meaning "long time ago")
        df["days_since_last_review"] = df["days_since_last_review"].fillna(
            df["days_since_last_review"].max()
        )
    # room_type → entire place
    if "room_type" in df.columns:
        df["is_entire_place"] = (df["room_type"].str.lower() == "entire home/apt").astype(int)
    # host_identity_verified → proxy flag
    if "host_identity_verified" in df.columns:
        df["is_superhost_verified"] = (
            df["host_identity_verified"]
            .astype(str)
            .str.lower()
            .isin(["t", "true", "yes", "y"])
            .astype(int)
        )
    # price_per_review
    if "price" in df.columns and "number_of_reviews" in df.columns:
        df["price_per_review"] = df["price"] / (df["number_of_reviews"].fillna(0) + 1)
    # review_intensity (annualized)
    if "reviews_per_month" in df.columns:
        df["review_intensity"] = df["reviews_per_month"].astype(float).fillna(0) * 12.0
    # area buckets for rough locality
    if "lat" in df.columns and "long" in df.columns:
        df["lat_bucket"] = df["lat"].round(2)
        df["long_bucket"] = df["long"].round(2)
    return df

def make_ohe():
    """
    Returns an OneHotEncoder that works across sklearn versions:
      - ≥1.2: uses sparse_output
      - ≤1.1: uses sparse
    """
    try:
        return OneHotEncoder(handle_unknown="ignore", sparse_output=False)
    except TypeError:
        return OneHotEncoder(handle_unknown="ignore", sparse=False)

# -----------------------------
# Main
# -----------------------------
def main():
    ensure_dirs()
    assert os.path.exists(RAW_PATH), f"Input CSV not found at {RAW_PATH}"

    # --- Part A: Audit & initial fixes ---
    df = pd.read_csv(RAW_PATH, low_memory=False)
    df = standardize_columns(df)

    candidate_numeric = [
        "price", "service_fee", "minimum_nights", "number_of_reviews", "reviews_per_month",
        "review_rate_number", "calculated_host_listings_count", "availability_365",
        "lat", "long", "price_clean", "price_dirty"
    ]
    df = coerce_numeric(df, [c for c in candidate_numeric if c in df.columns])

    df = normalize_categoricals(
        df,
        [c for c in ["room_type", "neighbourhood_group", "neighbourhood", "host_identity_verified"]
         if c in df.columns]
    )

    if "id" in df.columns:
        before = len(df)
        df = df.drop_duplicates(subset=["id"], keep="first")
        after = len(df)
        print(f"Removed {before - after} duplicate rows by id.")
    else:
        before = len(df)
        df = df.drop_duplicates(keep="first")
        after = len(df)
        print(f"Removed {before - after} exact duplicate rows.")

    # --- Part B: Outliers via IQR capping ---
    outlier_cols = [c for c in ["price", "service_fee", "reviews_per_month", "review_rate_number"] if c in df.columns]
    df = iqr_cap(df, outlier_cols, whisker=1.5)

    # --- Part C: Feature engineering ---
    df = engineer_features(df)

    # --- Part D: Encoding & Scaling (fit only) ---
    num_features = [c for c in [
        "price", "service_fee", "minimum_nights", "number_of_reviews", "reviews_per_month",
        "review_rate_number", "calculated_host_listings_count", "availability_365",
        "days_since_last_review", "price_per_review", "review_intensity", "lat", "long"
    ] if c in df.columns]

    cat_features = [c for c in ["room_type", "neighbourhood_group"] if c in df.columns]

    numeric_transformer = Pipeline(steps=[
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler())
    ])
    categorical_transformer = Pipeline(steps=[
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("onehot", make_ohe())
    ])

    preprocessor = ColumnTransformer(
        transformers=[
            ("num", numeric_transformer, num_features),
            ("cat", categorical_transformer, cat_features),
        ],
        remainder="drop"
    )

    # --- Save a human-readable clean CSV (with basic imputation) ---
    df_out = df.copy()
    for c in df_out.columns:
        if df_out[c].dtype.kind in "biufc":
            df_out[c] = df_out[c].fillna(df_out[c].median())
        else:
            if df_out[c].dropna().size:
                mode_val = df_out[c].mode(dropna=True).iloc[0]
            else:
                mode_val = "Unknown"
            df_out[c] = df_out[c].fillna(mode_val)
            # make pandas infer best dtype (avoids the FutureWarning you saw)
            df_out[c] = df_out[c].infer_objects(copy=False)

    os.makedirs(os.path.dirname(OUT_CLEAN), exist_ok=True)
    df_out.to_csv(OUT_CLEAN, index=False)
    print(f"Saved cleaned dataset to: {OUT_CLEAN}")
    print(f"Final shape: {df_out.shape}")

    # Fit the transformer (not persisted; just to validate)
    if num_features or cat_features:
        _ = preprocessor.fit_transform(df[num_features + cat_features])
        print("Preprocessor fitted for modeling readiness (not persisted).")

    # --- Optional: ydata-profiling report ---
    if GENERATE_PROFILE:
        try:
            from ydata_profiling import ProfileReport
            # read the saved clean CSV (or use df_out directly)
            prof_df = df_out
            if len(prof_df) > PROFILE_SAMPLE_MAX:
                prof_df = prof_df.sample(PROFILE_SAMPLE_MAX, random_state=RANDOM_STATE)
            os.makedirs(os.path.dirname(PROFILE_OUT), exist_ok=True)
            profile = ProfileReport(
                prof_df,
                title="Airbnb Cleaned Dataset – Profiling Report",
                explorative=True
            )
            profile.to_file(PROFILE_OUT)
            print(f"Saved profiling report to: {PROFILE_OUT}")

            # Open in default browser if possible (avoids PowerShell 'start' issues)
            try:
                webbrowser.open(f"file://{os.path.abspath(PROFILE_OUT)}")
            except Exception:
                pass
        except ImportError:
            print("ydata-profiling is not installed. Install it with:")
            print("  pip install ydata-profiling")
        except Exception as e:
            print(f"Could not generate profiling report: {e}")

if __name__ == "__main__":
    main()
>>>>>>> b00cacc1cdee8176d8aa7a6384673675c589dfe7
