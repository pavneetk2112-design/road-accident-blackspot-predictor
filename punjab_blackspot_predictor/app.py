"""
Road Accident Blackspot Predictor (Punjab) - REST backend (Flask).
Run:  python app.py   then open http://127.0.0.1:5000
Storage: MongoDB if MONGO_URI is set (and pymongo installed), else local JSON-lines file.
"""
import json, os, secrets, datetime
import pandas as pd, joblib
from flask import Flask, jsonify, request, send_from_directory, abort

ROOT = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(ROOT, "data")
app = Flask(__name__, static_folder=os.path.join(ROOT, "static"), static_url_path="")

if not os.path.exists(os.path.join(ROOT, "models", "risk_model.joblib")):
    raise SystemExit("Model not found. Run:  python ml/train.py   first.")
MODEL = joblib.load(os.path.join(ROOT, "models", "risk_model.joblib"))
ACC = pd.read_csv(os.path.join(D, "punjab_accidents.csv"))
BLACKSPOTS = json.load(open(os.path.join(D, "blackspots.json")))
STATS = json.load(open(os.path.join(D, "stats.json")))
METRICS = json.load(open(os.path.join(ROOT, "models", "metrics.json")))

# ---------- storage (MongoDB optional) ----------
PRED_FILE = os.path.join(D, "predictions.jsonl")
mongo_col = None
if os.environ.get("MONGO_URI"):
    try:
        from pymongo import MongoClient
        mongo_col = MongoClient(os.environ["MONGO_URI"], serverSelectionTimeoutMS=2000)["blackspot_punjab"]["predictions"]
        mongo_col.database.client.server_info()
        if mongo_col.database["accidents"].count_documents({}) == 0:       # seed once
            mongo_col.database["accidents"].insert_many(ACC.to_dict("records"))
            mongo_col.database["blackspots"].insert_many([dict(b) for b in BLACKSPOTS])
        print("MongoDB connected.")
    except Exception as e:
        print("MongoDB not available, using local file instead:", e); mongo_col = None

def save_prediction(doc):
    if mongo_col is not None:
        mongo_col.insert_one(dict(doc))
    else:
        with open(PRED_FILE, "a") as f: f.write(json.dumps(doc) + "\n")

# ---------- auth (demo) ----------
USERS = {"admin": {"password": "1234", "role": "Administrator"},
         "analyst": {"password": "1234", "role": "Analyst"}}
TOKENS = {}
def need_auth():
    tok = request.headers.get("Authorization", "").replace("Bearer ", "")
    if tok not in TOKENS: abort(401)

@app.post("/api/auth/login")
def login():
    b = request.get_json(force=True, silent=True) or {}
    u = USERS.get(b.get("username", ""))
    if not u or u["password"] != b.get("password"):
        return jsonify(error="Invalid username or password"), 401
    t = secrets.token_hex(16); TOKENS[t] = b["username"]
    return jsonify(token=t, role=u["role"], username=b["username"])

# ---------- data endpoints ----------
@app.get("/api/blackspots")
def blackspots():
    need_auth()
    lvl, road, weather = (request.args.get(k) for k in ("risk", "road_type", "weather"))
    out = BLACKSPOTS
    if lvl: out = [b for b in out if b["risk_level"] == lvl]
    if road: out = [b for b in out if b["top_road"] == road]
    if weather: out = [b for b in out if b["top_weather"] == weather]
    return jsonify(out)

@app.get("/api/blackspots/<int:i>")
def blackspot(i):
    need_auth()
    b = next((x for x in BLACKSPOTS if x["id"] == i), None)
    return (jsonify(b) if b else (jsonify(error="not found"), 404))

@app.get("/api/accidents")
def accidents():
    need_auth()
    d = ACC
    for col in ("road_type", "weather", "accident_severity"):
        v = request.args.get(col)
        if v: d = d[d[col] == v]
    limit = min(int(request.args.get("limit", 200)), 1000)
    return jsonify(d.head(limit)[["accident_id", "date", "time", "latitude", "longitude", "road_type", "weather",
                                  "accident_severity", "cause", "risk_class"]].to_dict("records"))

@app.get("/api/stats")
def stats():
    need_auth()
    return jsonify(STATS)

@app.get("/api/metrics")
def metrics():
    need_auth()
    return jsonify(METRICS)

@app.post("/api/predict")
def predict():
    need_auth()
    b = request.get_json(force=True)
    try:
        hour = int(b["hour"]); road = b["road_type"]; weather = b["weather"]
        vis = b.get("visibility") or {"clear": "high", "rain": "medium", "fog": "low"}[weather]
        weekend = int(b.get("is_weekend", 0)); lanes = int(b.get("lanes", 2)); temp = float(b.get("temperature", 28))
    except (KeyError, ValueError):
        return jsonify(error="Missing or invalid fields"), 400
    if not 0 <= hour <= 23: return jsonify(error="hour must be 0-23"), 400
    peak = int(hour in (8, 9, 10, 17, 18, 19, 20))
    row = pd.DataFrame([{"road_type": road, "weather": weather, "visibility": vis, "hour": hour,
                         "is_weekend": weekend, "lanes": lanes, "temperature": temp, "is_peak_hour": peak}])
    probs = dict(zip(MODEL.classes_, MODEL.predict_proba(row)[0]))
    risk = max(probs, key=probs.get)
    res = {"risk": risk, "probabilities": {k: round(float(v), 3) for k, v in probs.items()}}
    save_prediction({**res, "input": row.iloc[0].to_dict(), "user": TOKENS[request.headers["Authorization"].replace("Bearer ", "")],
                     "created_at": datetime.datetime.utcnow().isoformat()})
    return jsonify(res)

@app.get("/")
def home():
    return send_from_directory(app.static_folder, "index.html")

if __name__ == "__main__":
    app.run(debug=False, port=5000)
