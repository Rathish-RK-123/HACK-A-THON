
import os, io, re, json, time
from dotenv import load_dotenv
from flask import Flask, request, jsonify
from paddleocr import PaddleOCR
from PIL import Image
from pdf2image import convert_from_bytes
import requests

load_dotenv()
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
OPENROUTER_URL = os.getenv("OPENROUTER_URL", "https://openrouter.ai/api/v1/chat/completions")
MODEL = os.getenv("OPENROUTER_MODEL", "meta-llama/llama-3-8b-instruct")

if not OPENROUTER_API_KEY:
    raise RuntimeError("OPENROUTER_API_KEY needed in .env")

HEADERS = {"Authorization": f"Bearer {OPENROUTER_API_KEY}", "Content-Type": "application/json"}

app = Flask(__name__)
ocr = PaddleOCR(use_angle_cls=True, lang="en")  # choose languages you need

# In-memory store for demo: {doc_id: {"text":..., "facts": {...}}}
DOC_STORE = {}

# regexes
AMOUNT_RE = re.compile(r"(?:₹|Rs\.?|INR)?\s?([0-9]+(?:[,][0-9]{3})*(?:\.[0-9]{1,2})?)")
DATE_RE = re.compile(r"\b(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})\b")
GST_RE = re.compile(r"\b[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][A-Z0-9]{3}\b")
PAN_RE = re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b")
AADHAAR_RE = re.compile(r"\b\d{4}\s?\d{4}\s?\d{4}\b")

def run_ocr_bytes(content_bytes, filename):
    # If PDF, convert first page to image
    if filename.lower().endswith(".pdf"):
        pages = convert_from_bytes(content_bytes, first_page=1, last_page=1)
        image = pages[0].convert("RGB")
        img_bytes = io.BytesIO()
        image.save(img_bytes, format="PNG")
        input_for_ocr = img_bytes.getvalue()
    else:
        # assume image
        input_for_ocr = content_bytes

    # PaddleOCR: note: passing bytes works in some setups; otherwise save and pass path
    res = ocr.ocr(input_for_ocr, cls=True)
    lines = []
    for page in res:
        for item in page:
            try:
                text = item[-1][0]
                conf = float(item[-1][1])
            except:
                continue
            lines.append({"text": text, "confidence": conf})
    full_text = "\n".join([l["text"] for l in lines])
    return full_text, lines

def extract_facts_from_text(text):
    # amounts: find all numeric amounts and convert to floats (take cleaned)
    raw_amounts = AMOUNT_RE.findall(text)
    amounts = []
    for a in raw_amounts:
        a_clean = a.replace(",", "")
        try:
            amounts.append(float(a_clean))
        except:
            continue
    # heuristics: compute top 3 largest amounts and monthly estimate if repeated sequence
    amounts_sorted = sorted(amounts, reverse=True)
    total_count = len(amounts_sorted)
    largest = amounts_sorted[:3]
    # Look for GST/PAN/Aadhaar
    gst = GST_RE.search(text)
    pan = PAN_RE.search(text)
    aadhaar = AADHAAR_RE.search(text)
    dates = DATE_RE.findall(text)
    # crude monthly turnover heuristic: if there are many entries, sum last N (demo)
    monthly_estimate = None
    if amounts:
        # if many amounts, take median or sum of last 10 small transactions as rough turnover
        monthly_estimate = sum(amounts[:10])  # simple heuristic; change to your logic
    facts = {
        "amounts_found": largest,
        "num_amounts": total_count,
        "monthly_estimate_sample": monthly_estimate,
        "gst_found": gst.group(0) if gst else None,
        "pan_found": pan.group(0) if pan else None,
        "aadhaar_found": bool(aadhaar),
        "dates_found": dates[:5]
    }
    return facts

def call_openrouter_with_prompt(messages, max_tokens=512, temperature=0.2):
    payload = {
        "model": MODEL,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature
    }
    r = requests.post(OPENROUTER_URL, headers=HEADERS, json=payload, timeout=60)
    if r.status_code != 200:
        # bubble up for debugging; in prod, handle gracefully
        raise Exception(f"OpenRouter error {r.status_code}: {r.text}")
    return r.json()["choices"][0]["message"]["content"]

@app.route("/upload-doc", methods=["POST"])
def upload_doc():
    """
    Upload a document (image/pdf). Returns doc_id and extracted facts.
    """
    if "file" not in request.files:
        return jsonify({"error":"file required"}), 400
    f = request.files["file"]
    content = f.read()
    try:
        text, lines = run_ocr_bytes(content, f.filename or "file")
    except Exception as e:
        return jsonify({"error":"ocr failed", "details": str(e)}), 500

    facts = extract_facts_from_text(text)
    doc_id = f"doc_{int(time.time()*1000)}"
    DOC_STORE[doc_id] = {"text": text, "lines": lines, "facts": facts, "filename": f.filename}
    return jsonify({"doc_id": doc_id, "facts": facts}), 200

@app.route("/chat", methods=["POST"])
def chat():
    """
    POST body: { "user_id": "...", "doc_id": "...", "message": "Am I eligible?" }
    If doc_id given, we include EXTRACTED_FACTS in system prompt to the model and instruct to base answer on it.
    """
    body = request.get_json() or {}
    message = body.get("message")
    doc_id = body.get("doc_id")
    if not message:
        return jsonify({"error":"message required"}), 400

    extracted = DOC_STORE.get(doc_id) if doc_id else None
    # Build system prompt
    system_prompt = (
        "You are a highly accurate financial eligibility assistant for small businesses in India. "
        "When EXTRACTED_FACTS are provided, you MUST use ONLY those facts to decide eligibility — do not hallucinate other data. "
        "Always state which extracted fact you used (e.g., 'based on monthly_estimate_sample = ₹50,000'). "
        "Return a short answer: eligibility (Yes/No), reason (1-3 bullets citing facts), recommended schemes (name + why), estimated maximum loan amount (rough), and required documents (list). "
        "If facts are ambiguous or missing, ask the user to upload specific docs (bank statements for 3 months, GST returns, ITR)."
    )
    messages = [{"role":"system", "content": system_prompt}]

    # If doc provided, include EXTRACTED_FACTS as a system/context message (explicit)
    if extracted:
        facts_text = json.dumps(extracted["facts"], indent=2)
        messages.append({"role":"system", "content": f"EXTRACTED_FACTS: {facts_text}"})
        # also include a short snippet of OCR text for reference (trim)
        snippet = extracted["text"][:1500]
        messages.append({"role":"system", "content": f"OCR_SNIPPET: {snippet}"})

    # include user message
    messages.append({"role":"user", "content": message})

    try:
        answer = call_openrouter_with_prompt(messages, max_tokens=600, temperature=0.0)
    except Exception as e:
        return jsonify({"error":"llm_call_failed", "details": str(e)}), 500

    # OPTIONAL: you can parse the returned answer for structured fields here
    return jsonify({"reply": answer}), 200

if __name__ == "__main__":
    app.run(port=5000, debug=True)
