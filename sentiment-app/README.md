# SentimentIQ – Sentiment Analysis Web App

## Project Structure
```
sentiment-app/
├── backend/
│   ├── app.py              # Flask API
│   └── requirements.txt
└── frontend/
    ├── public/index.html
    ├── src/
    │   ├── App.js
    │   ├── App.css
    │   └── index.js
    └── package.json
```

## Setup & Run

### Backend (Flask)
```bash
cd backend
pip install -r requirements.txt
python app.py
# Runs on http://localhost:5000
```

### Frontend (React)
```bash
cd frontend
npm install
npm start
# Runs on http://localhost:3000
```

## Features
- Single text sentiment analysis (Positive / Negative / Neutral)
- Confidence score with visual bar
- Keyword highlighting with sentiment tags
- Bulk analysis (paste multiple lines)
- CSV export of bulk results
- NLP: tokenisation, negation handling, intensifier weighting, tanh normalisation

## API Endpoints
- `POST /analyse` – `{ "text": "..." }` → sentiment result
- `POST /bulk`    – `{ "texts": [{ "id": 1, "text": "..." }] }` → array of results
- `GET  /health`  – server health check
