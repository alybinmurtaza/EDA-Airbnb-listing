# EDA-Airbnb-listing
Clean, transform, and prepare an Airbnb listings dataset for analysis/modeling. Outputs a tidy Cleaned_Airbnb.csv and  an automated EDA report.





## 🚀 Highlights

* Robust pipeline: audit → clean → impute → outliers → feature engineering → encode/scale (demo)
* Reproducible structure (`data/raw`, `data/processed`, `src`)
* Works on old/new scikit-learn versions
*  **ydata-profiling** HTML report

---

## 📂 Project Structure

```
DS-A02/
├─ data/
│  ├─ raw/                 # place input CSV here (listings_airbnb.csv)
│  └─ processed/           # outputs (Cleaned_Airbnb.csv)
├─ reports/                # optional profiling HTML
├─ src/
│  └─ assignment2_solution.py
└─ README.md
```

---

## 🧰 Setup (Windows / PowerShell)

```powershell
# 1) Go to project root
cd D:\DS\DS-A02

# 2) Create & activate venv
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip

# 3) Install deps
pip install pandas numpy scikit-learn matplotlib
pip install ydata-profiling
```

---

## 📥 Data

Put your CSV at:

```
data/raw/listings_airbnb.csv
```

If your file has a different name, either rename it to `listings_airbnb.csv` or update `RAW_PATH` in the script.

---

## ▶️ Run

```powershell
# from project root, with venv activated
python .\src\assignment2_solution.py
```

**What you’ll see**

* Duplicate removal count
* `Saved cleaned dataset to: data\processed\Cleaned_Airbnb.csv`
* Final shape (rows, columns)
* “Preprocessor fitted…” (encoding/scaling demo)

---

## 📊 Automated EDA (HTML)

Enable inside the script:

```python
# in assignment2_solution.py
GENERATE_PROFILE = True
```

Run again:

```powershell
python .\src\assignment2_solution.py
```

Open:

```
reports/airbnb_profile.html
```

---

## 🔧 What the Pipeline Does (brief)

* **Standardize columns** to snake_case
* **Type fixes** for numeric strings (remove `$`, `,`, spaces)
* **De-duplicate** by `id`
* **Outliers** via **IQR capping** on key numeric columns
* **Imputation:** median (numeric), most-frequent (categorical)
* **Feature engineering:**

  * `days_since_last_review`
  * `is_entire_place`, `is_superhost_verified`
  * `price_per_review`, `review_intensity`
  * `lat_bucket`, `long_bucket`
* **Encoding/Scaling (demo):** `ColumnTransformer` with One-Hot + StandardScaler
  *(we save a human-readable CSV; the scaled/encoded matrix is for modeling later)*

---

## ✅ Repro Tips

* Keep the dataset at `data/raw/listings_airbnb.csv`
* Run from the project root
* Use the project venv (`.venv`)
* If scikit-learn version differs, the script auto-handles `OneHotEncoder` (`sparse_output` vs `sparse`)

---

## 📄 Output

* `data/processed/Cleaned_Airbnb.csv`
* `reports/airbnb_profile.html`

---

## ✍️ Notes

This repo is for a course assignment on **data wrangling**.


