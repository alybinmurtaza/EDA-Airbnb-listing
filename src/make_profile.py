import pandas as pd
from ydata_profiling import ProfileReport

df = pd.read_csv("data/processed/Cleaned_Airbnb.csv", low_memory=False)
profile = ProfileReport(
    df,
    title="Airbnb Cleaned Dataset  Profiling Report",
    explorative=True
)
profile.to_file("reports/airbnb_profile.html")
print("Saved profiling report to reports/airbnb_profile.html")
