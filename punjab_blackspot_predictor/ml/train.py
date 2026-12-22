"""
Step 1-4 of the pipeline: load -> clean (Punjab only) -> analyse -> train model -> build blackspots.
Run:  python ml/train.py
Outputs: data/punjab_accidents.csv, models/risk_model.joblib, models/metrics.json,
         data/blackspots.json, data/stats.json
"""
import json, os
import numpy as np, pandas as pd, joblib
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.metrics import accuracy_score, precision_recall_fscore_support, classification_report, confusion_matrix

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D, M = os.path.join(ROOT, "data"), os.path.join(ROOT, "models")

# ---------- 1. LOAD + CLEAN (Punjab only) ----------
raw = pd.read_csv(os.path.join(D, "raw_indian_roads.csv"))
print("Raw rows (all states):", len(raw))
df = raw[raw["state"].str.strip().str.lower() == "punjab"].copy()
print("Punjab rows:", len(df))
df = df.drop_duplicates("accident_id").dropna()
df["date"] = pd.to_datetime(df["date"])
df["hour"] = df["hour"].astype(int)
df["time_of_day"] = pd.cut(df["hour"], [-1, 5, 11, 17, 21, 24],
                           labels=["Night", "Morning", "Afternoon", "Evening", "Late night"]).astype(str)
# risk class label from the dataset's risk_score
df["risk_class"] = pd.cut(df["risk_score"], [0, 0.30, 0.60, 1.01], labels=["Low", "Medium", "High"]).astype(str)
df.to_csv(os.path.join(D, "punjab_accidents.csv"), index=False)
print("Clean Punjab rows:", len(df)); print(df["risk_class"].value_counts().to_string())

# ---------- 2. FEATURES + MODEL ----------
CAT = ["road_type", "weather", "visibility"]
NUM = ["hour", "is_weekend", "lanes", "temperature", "is_peak_hour"]
X, y = df[CAT + NUM], df["risk_class"]       # cause/severity/risk_score are NOT used as inputs (leakage)
Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)
pre = ColumnTransformer([("cat", OneHotEncoder(handle_unknown="ignore"), CAT),
                         ("num", StandardScaler(), NUM)])
models = {
    "Logistic Regression": Pipeline([("pre", pre), ("clf", LogisticRegression(max_iter=1000, class_weight="balanced"))]),
    "Random Forest Classifier": Pipeline([("pre", pre), ("clf", RandomForestClassifier(
        n_estimators=300, max_depth=12, min_samples_leaf=3, class_weight="balanced", random_state=42, n_jobs=-1))]),
}
metrics = {}
for name, m in models.items():
    m.fit(Xtr, ytr); p = m.predict(Xte)
    pr, rc, f1, _ = precision_recall_fscore_support(yte, p, average="weighted", zero_division=0)
    metrics[name] = {"accuracy": round(accuracy_score(yte, p), 4), "precision": round(pr, 4),
                     "recall": round(rc, 4), "f1": round(f1, 4)}
    print(f"\n== {name} ==\n", classification_report(yte, p, zero_division=0))
rf = models["Random Forest Classifier"]
labels = ["Low", "Medium", "High"]
metrics["confusion_matrix_rf"] = {"labels": labels, "matrix": confusion_matrix(yte, rf.predict(Xte), labels=labels).tolist()}
names = rf.named_steps["pre"].get_feature_names_out()
imp = sorted(zip(names, rf.named_steps["clf"].feature_importances_), key=lambda t: -t[1])[:8]
metrics["feature_importance_rf"] = [{"feature": f.split("__")[1], "importance": round(float(v), 4)} for f, v in imp]
metrics["train_rows"], metrics["test_rows"] = len(Xtr), len(Xte)
joblib.dump(rf, os.path.join(M, "risk_model.joblib"))
json.dump(metrics, open(os.path.join(M, "metrics.json"), "w"), indent=2)

# ---------- 3. BLACKSPOTS (grid clustering, ~2 km cells) ----------
CELL = 0.02
df["gy"] = (df["latitude"] // CELL).astype(int); df["gx"] = (df["longitude"] // CELL).astype(int)
sev_w = {"minor": 1, "major": 2, "fatal": 3}
df["sev_w"] = df["accident_severity"].map(sev_w)
g = df.groupby(["gy", "gx"])
bs = g.agg(accident_count=("accident_id", "count"), severity_index=("sev_w", "sum"),
           fatal=("accident_severity", lambda s: int((s == "fatal").sum())),
           latitude=("latitude", "mean"), longitude=("longitude", "mean"),
           top_weather=("weather", lambda s: s.mode().iat[0]), top_road=("road_type", lambda s: s.mode().iat[0]),
           top_cause=("cause", lambda s: s.mode().iat[0]), avg_risk=("risk_score", "mean")).reset_index(drop=True)
q_hi, q_md = bs["severity_index"].quantile(0.80), bs["severity_index"].quantile(0.50)
bs["risk_level"] = np.where(bs["severity_index"] >= q_hi, "High", np.where(bs["severity_index"] >= q_md, "Medium", "Low"))
bs = bs.sort_values("severity_index", ascending=False).reset_index(drop=True)
bs["id"] = bs.index + 1
bs["name"] = bs.apply(lambda r: f"Hotspot #{r['id']} ({r.latitude:.3f}N, {r.longitude:.3f}E)", axis=1)
bs = bs.round({"latitude": 5, "longitude": 5, "avg_risk": 3})
bs.to_json(os.path.join(D, "blackspots.json"), orient="records", indent=1)

# ---------- 4. STATS FOR DASHBOARD ----------
stats = {
  "total": len(df),
  "by_time_bucket": df.groupby(pd.cut(df["hour"], [-1,2,5,8,11,14,17,20,23], labels=["0-3","3-6","6-9","9-12","12-15","15-18","18-21","21-24"]), observed=False).size().to_dict(),
  "by_weather": df["weather"].value_counts().to_dict(),
  "by_road_type": df["road_type"].value_counts().to_dict(),
  "by_severity": df["accident_severity"].value_counts().to_dict(),
  "by_cause": df["cause"].value_counts().to_dict(),
  "by_year": df.groupby(df["date"].dt.year).size().astype(int).to_dict(),
  "by_day": df["day_of_week"].value_counts().to_dict(),
  "risk_class": df["risk_class"].value_counts().to_dict(),
  "date_range": [str(df["date"].min().date()), str(df["date"].max().date())],
}
stats["by_time_bucket"] = {str(k): int(v) for k, v in stats["by_time_bucket"].items()}
# real Punjab state-level weather figures (MoRTH 2016) from the second uploaded file
w = pd.read_csv(os.path.join(D, "raw_weather_state_level.csv"))
row = w[w["State/ UT"].str.strip() == "Punjab"].iloc[0]
cats = {"Fine/Clear": "Fine/Clear", "Mist/Foggy": "Mist/ Foggy", "Cloudy": "Cloudy", "Rainy": "Rainy",
        "Snowfall": "Snowfall", "Hail/Sleet": "Hail/Sleet", "Dust Storm": "Dust Storm", "Others": "Others"}
stats["punjab_weather_2016"] = {k: {"accidents": int(row[f"{c} - Total Accidents - 2016"]),
                                    "killed": int(row[f"{c} - Persons Killed - 2016"])} for k, c in cats.items()}
json.dump(stats, open(os.path.join(D, "stats.json"), "w"), indent=2)
print("\nDone. Blackspots:", len(bs), bs["risk_level"].value_counts().to_dict())
