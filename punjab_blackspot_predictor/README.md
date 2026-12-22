# Road Accident Blackspot Predictor - Punjab

Pipeline: Data collection -> Cleaning -> Analysis -> Machine Learning (Random Forest) -> Storage -> REST API -> Interactive map dashboard.

## Run in VS Code (Windows / Mac / Linux)
1. Install Python 3.10+ and open this folder in VS Code (File > Open Folder).
2. Open a terminal (Ctrl+`) and run:
   ```
   pip install -r requirements.txt
   python ml/train.py        # cleans data (Punjab only), trains model, builds blackspots
   python app.py             # starts the server
   ```
3. Open http://127.0.0.1:5000 in the browser. Login: **admin / 1234**
   (The map needs internet for Leaflet and OpenStreetMap tiles.)

## Folder structure
- `data/raw_indian_roads.csv` - original 20,000-row dataset (7 states); `data/raw_weather_state_level.csv` - MoRTH weather-wise accidents 2014 & 2016
- `data/punjab_accidents.csv` - cleaned Punjab-only records (generated)
- `ml/train.py` - cleaning, feature engineering, Logistic Regression vs Random Forest, blackspot grid clustering, stats
- `models/` - saved model and metrics.json
- `app.py` - REST API: `/api/auth/login`, `/api/blackspots`, `/api/blackspots/<id>`, `/api/accidents`, `/api/predict`, `/api/stats`, `/api/metrics`
- `static/` - HTML, CSS, JavaScript, Leaflet.js dashboard

## MongoDB (optional)
Install MongoDB Community, `pip install pymongo`, then set `MONGO_URI=mongodb://localhost:27017` before `python app.py`.
Collections: accidents, blackspots, predictions. Without it, predictions are saved to `data/predictions.jsonl`.

## Honest notes (important for your viva)
- Only rows with state = "Punjab" are used (2,577 records, 2022-01-01 to 2025-04-15).
- In this dataset every Punjab row is tagged city = Chandigarh and lies within about 22 km of Chandigarh (lat 30.6-30.8, lon 76.7-76.9). So the map shows blackspots in this region, not all districts. The pipeline is district-ready: replace `data/raw_indian_roads.csv` with a bigger Punjab file with the same columns and re-run `python ml/train.py`.
- The dataset's `risk_score` is used to make the Low/Medium/High label; `risk_score`, `cause` and `accident_severity` are NOT used as model inputs (to avoid data leakage).
- Backend is Python Flask (not Java Spring). Hotspot names are coordinates because the dataset has no road names.

## Punjab cities on the map
`static/cities.js` holds 24 real Punjab cities (reference pins only). The dashboard opens on the whole of Punjab; the "District / city" dropdown zooms to a city and reports the nearest hotspots. These pins are NOT accident data - the dataset only has accident records for the Chandigarh region.
