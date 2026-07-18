from flask import Flask, request, jsonify
from flask_cors import CORS
import re
import math
import os
import tempfile

app = Flask(__name__)
CORS(app)

# ─── Configuration ────────────────────────────────────────────────────────────
ALLOWED_AUDIO_EXTENSIONS = {"mp3", "wav", "ogg", "flac", "m4a", "aac", "wma", "opus"}
ALLOWED_VIDEO_EXTENSIONS = {"mp4", "mov", "avi", "mkv", "webm", "flv", "wmv", "mpeg", "mpg"}
MAX_CONTENT_LENGTH = 500 * 1024 * 1024  # 500 MB
app.config["MAX_CONTENT_LENGTH"] = MAX_CONTENT_LENGTH


def allowed_file(filename: str, allowed_set: set) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in allowed_set


# ─── Sentiment Lexicon ────────────────────────────────────────────────────────
POSITIVE_WORDS = {
    "good","great","excellent","amazing","wonderful","fantastic","love","like",
    "happy","joy","joyful","positive","best","superb","outstanding","awesome",
    "brilliant","perfect","beautiful","nice","pleasant","delightful","enjoy",
    "enjoyed","impressive","incredible","magnificent","marvelous","terrific",
    "glad","pleased","satisfied","helpful","recommend","recommended","easy",
    "fast","quick","efficient","reliable","clean","clear","smart","innovative",
    "creative","friendly","fun","exciting","interesting","powerful","strong",
    "safe","secure","honest","trustworthy","useful","valuable","affordable",
    "quality","win","winning","success","successful","improve","improved","better",
    "enthusiastic","optimistic","confident","inspired","motivated","energetic",
    "grateful","thankful","appreciative","passionate","caring","compassionate",
    "generous","kind","gentle","warm","cheerful","content","peaceful","calm",
    "hopeful","brave","courageous","patient","humble","empathetic","loving",
    "flawless","seamless","smooth","polished","premium","exceptional","elite",
    "superior","top","leading","advanced","robust","stable","accurate","precise",
    "thorough","effective","productive","capable","skilled","competent",
    "professional","expert","talented","gifted","versatile","agile",
    "convenient","accessible","intuitive","responsive","engaging","immersive",
    "rewarding","enriching","fulfilling","meaningful","impactful","transformative",
    "refreshing","uplifting","encouraging","supportive","collaborative","inclusive",
    "transparent","authentic","genuine","legit","proven","trusted","endorsed",
    "celebrated","acclaimed","breakthrough","gain","profit","growth","progress",
    "flourish","thrive","prosper","achieve","achieved","milestone",
}

NEGATIVE_WORDS = {
    "bad","terrible","awful","horrible","poor","worst","hate","dislike",
    "sad","angry","negative","disappointing","disappointed","disappoint",
    "boring","dull","ugly","nasty","rude","broken","useless","fail","failed",
    "failure","slow","waste","expensive","overpriced","fraud","scam","lie",
    "lied","liar","wrong","error","bug","crash","problem","issue","annoying",
    "frustrating","frustrated","difficult","hard","confusing","confused",
    "dangerous","harmful","risky","misleading","fake","false","toxic","painful",
    "hurt","damage","damaged","loss","lost","regret","regretted","avoid","avoided",
    "miserable","depressed","hopeless","helpless","anxious","worried","stressed",
    "overwhelmed","exhausted","drained","burnout","bitter","resentful",
    "jealous","envious","hostile","aggressive","violent","cruel","heartless",
    "careless","negligent","irresponsible","selfish","greedy","corrupt","dishonest",
    "unreliable","unstable","inconsistent","inaccurate","inefficient","ineffective",
    "flawed","defective","faulty","outdated","obsolete","inferior","substandard",
    "mediocre","inadequate","insufficient","incomplete","unfinished","buggy","glitchy",
    "laggy","unresponsive","bloated","cluttered","messy","chaotic","disorganized",
    "inconvenient","inaccessible","complicated","convoluted","unintuitive","tedious",
    "repetitive","redundant","pointless","worthless","meaningless","irrelevant",
    "mislead","deceive","deceived","cheat","cheated","manipulate","manipulated",
    "exploit","exploited","abuse","abused","neglect","neglected","abandon","abandoned",
    "reject","rejected","ignore","ignored","dismiss","dismissed","betray","betrayed",
    "missing","lacking","deficit","decline","declined","collapse","collapsed",
    "bankrupt","penalty","punish","punished","shrink","dropped",
}

NEGATION_WORDS = {
    "not","no","never","neither","nor","hardly","barely","scarcely",
    "don't","doesn't","didn't","won't","wouldn't","can't","cannot",
}
INTENSIFIERS = {
    "very","extremely","really","so","absolutely","totally","utterly",
    "completely","highly","incredibly","deeply",
}


def tokenize(text: str) -> list:
    return re.findall(r"[a-z']+", text.lower())


def analyse(text: str) -> dict:
    tokens = tokenize(text)
    score = 0.0
    keywords = {}

    i = 0
    while i < len(tokens):
        word = tokens[i]
        negated     = tokens[i - 1] in NEGATION_WORDS if i > 0 else False
        intensified = tokens[i - 1] in INTENSIFIERS   if i > 0 else False
        multiplier  = 1.5 if intensified else 1.0

        if word in POSITIVE_WORDS:
            delta = multiplier * (1.0 if not negated else -1.0)
            score += delta
            keywords[word] = "negative" if negated else "positive"
        elif word in NEGATIVE_WORDS:
            delta = multiplier * (-1.0 if not negated else 1.0)
            score += delta
            keywords[word] = "positive" if negated else "negative"
        i += 1

    normalised = math.tanh(score / max(len(tokens) ** 0.5, 1))

    if normalised > 0.15:
        label = "Positive"
    elif normalised < -0.15:
        label = "Negative"
    else:
        label = "Neutral"

    confidence = round(abs(normalised) * 100, 1)
    confidence = max(confidence, 10.0)

    return {
        "label": label,
        "score": round(normalised, 4),
        "confidence": confidence,
        "keywords": keywords,
        "word_count": len(tokens),
    }


# ─── Transcription ────────────────────────────────────────────────────────────
def transcribe_media(file_path: str, media_type: str) -> dict:
    # Option A: local Whisper
    try:
        import whisper
        model = whisper.load_model("base")
        result = model.transcribe(file_path)
        return {"transcript": result["text"], "method": "whisper-local", "error": None}
    except ImportError:
        pass
    except Exception as exc:
        return {"transcript": "", "method": "whisper-local", "error": str(exc)}

    # Option B: OpenAI Whisper API
    api_key = os.environ.get("OPENAI_API_KEY")
    if api_key:
        try:
            from openai import OpenAI
            client = OpenAI(api_key=api_key)
            with open(file_path, "rb") as f:
                response = client.audio.transcriptions.create(
                    model="whisper-1",
                    file=f,
                    response_format="text",
                )
            return {"transcript": response, "method": "openai-whisper-api", "error": None}
        except Exception as exc:
            return {"transcript": "", "method": "openai-whisper-api", "error": str(exc)}

    return {
        "transcript": "",
        "method": "none",
        "error": (
            "No transcription engine available. "
            "Install 'openai-whisper' for local transcription, "
            "or set OPENAI_API_KEY to use the OpenAI Whisper API."
        ),
    }


# ─── Routes ───────────────────────────────────────────────────────────────────
@app.route("/analyse", methods=["POST"])
def analyse_text():
    data = request.get_json(force=True)
    text = data.get("text", "").strip()
    if not text:
        return jsonify({"error": "No text provided"}), 400
    return jsonify(analyse(text))


@app.route("/bulk", methods=["POST"])
def bulk_analyse():
    data = request.get_json(force=True)
    texts = data.get("texts", [])
    if not texts:
        return jsonify({"error": "No texts provided"}), 400
    results = []
    for item in texts:
        text = item.get("text", "").strip()
        result = (
            analyse(text)
            if text
            else {"label": "Neutral", "score": 0, "confidence": 0, "keywords": {}, "word_count": 0}
        )
        results.append({"id": item.get("id"), "text": text, **result})
    return jsonify({"results": results})


@app.route("/audio", methods=["POST"])
def analyse_audio():
    if "file" not in request.files:
        return jsonify({"error": "No file part in request. Use multipart/form-data with field name 'file'."}), 400
    f = request.files["file"]
    if f.filename == "":
        return jsonify({"error": "No file selected."}), 400
    if not allowed_file(f.filename, ALLOWED_AUDIO_EXTENSIONS):
        return jsonify({
            "error": f"Unsupported audio format. Allowed: {', '.join(sorted(ALLOWED_AUDIO_EXTENSIONS))}"
        }), 415

    suffix = "." + f.filename.rsplit(".", 1)[1].lower()
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        f.save(tmp.name)
        tmp_path = tmp.name

    try:
        file_size_kb = round(os.path.getsize(tmp_path) / 1024, 1)
        transcription = transcribe_media(tmp_path, "audio")
        transcript_text = transcription["transcript"].strip()
        sentiment = (
            analyse(transcript_text)
            if transcript_text
            else {"label": "Neutral", "score": 0, "confidence": 0, "keywords": {}, "word_count": 0}
        )
        return jsonify({
            "filename": f.filename,
            "file_size_kb": file_size_kb,
            "media_type": "audio",
            "transcription": transcription,
            "sentiment": sentiment,
        })
    finally:
        os.unlink(tmp_path)


@app.route("/video", methods=["POST"])
def analyse_video():
    if "file" not in request.files:
        return jsonify({"error": "No file part in request. Use multipart/form-data with field name 'file'."}), 400
    f = request.files["file"]
    if f.filename == "":
        return jsonify({"error": "No file selected."}), 400
    if not allowed_file(f.filename, ALLOWED_VIDEO_EXTENSIONS):
        return jsonify({
            "error": f"Unsupported video format. Allowed: {', '.join(sorted(ALLOWED_VIDEO_EXTENSIONS))}"
        }), 415

    suffix = "." + f.filename.rsplit(".", 1)[1].lower()
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        f.save(tmp.name)
        tmp_path = tmp.name

    try:
        file_size_kb = round(os.path.getsize(tmp_path) / 1024, 1)
        transcription = transcribe_media(tmp_path, "video")
        transcript_text = transcription["transcript"].strip()
        sentiment = (
            analyse(transcript_text)
            if transcript_text
            else {"label": "Neutral", "score": 0, "confidence": 0, "keywords": {}, "word_count": 0}
        )
        return jsonify({
            "filename": f.filename,
            "file_size_kb": file_size_kb,
            "media_type": "video",
            "transcription": transcription,
            "sentiment": sentiment,
        })
    finally:
        os.unlink(tmp_path)


@app.route("/media/formats", methods=["GET"])
def media_formats():
    return jsonify({
        "audio": sorted(ALLOWED_AUDIO_EXTENSIONS),
        "video": sorted(ALLOWED_VIDEO_EXTENSIONS),
        "max_size_mb": MAX_CONTENT_LENGTH // (1024 * 1024),
    })


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"})


@app.errorhandler(413)
def request_entity_too_large(e):
    return jsonify({
        "error": f"File too large. Maximum upload size is {MAX_CONTENT_LENGTH // (1024 * 1024)} MB."
    }), 413


if __name__ == "__main__":
    app.run(debug=True, port=5000)