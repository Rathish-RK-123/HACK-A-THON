import os
import sys
import uuid
import json
import requests
from io import BytesIO
from dotenv import load_dotenv
from werkzeug.utils import secure_filename
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, send_file
from flask_login import LoginManager, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from models import db, User

# --- Library Check for Docx ---
try:
    from docx import Document
except ImportError:
    print("Warning: 'python-docx' is not installed. Chat download will fail.")
    Document = None

# --- Configuration & Setup ---
load_dotenv()

# [SAFETY CHECK] Ensure Encryption Key Exists
if not os.getenv("AES_SECRET_KEY"):
    print("CRITICAL WARNING: 'AES_SECRET_KEY' is missing from .env file.")
    print("Generating a new key for this session, but DATA WILL BE LOST on restart.")

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
MODEL = "meta-llama/llama-3-8b-instruct"

app = Flask(__name__)
app.config['SECRET_KEY'] = 'dev-key-change-this-in-production'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = 'static/uploads'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'pdf'}

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# --- Initialize Extensions ---
db.init_app(app)
login_manager = LoginManager()
login_manager.login_view = 'login'
login_manager.init_app(app)

# --- OCR Setup ---
print("Initializing OCR Model...")
# 1. Try importing standard way
# 2. If fail, append local 'EasyOCR' path and try again
try:
    from easyocr import Reader
except ImportError:
    print("Standard import failed. Attempting local import from 'EasyOCR' folder...")
    sys.path.append(os.path.abspath("EasyOCR"))
    try:
        from easyocr import Reader
    except ImportError:
        print("Error: EasyOCR not found in system or local folder.")
        Reader = None

# 3. Initialize the model if Reader class was successfully imported
if Reader:
    try:
        # gpu=False ensures it runs on standard machines without CUDA
        ocr_reader = Reader(['en'], gpu=False) 
        print("OCR Model Ready.")
    except Exception as e:
        print(f"Error initializing OCR instance: {e}")
        ocr_reader = None
else:
    ocr_reader = None

# --- Helper Functions ---
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def is_image(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in {'png', 'jpg', 'jpeg'}

def perform_ocr(image_path):
    if not ocr_reader:
        return "OCR Library not available."
    try:
        result = ocr_reader.readtext(image_path, detail=0)
        return " ".join(result)
    except Exception as e:
        print(f"OCR Error: {e}")
        return ""

def get_ai_suggestions(user_context):
    """Generates 3 specific loan schemes based on document text."""
    if not OPENROUTER_API_KEY:
        return [
            {"name": "System Demo Loan", "type": "Demo", "amount": "₹5 Lakhs", "roi": "10%", "reason": "API Key missing. Showing demo data."}
        ]

    prompt = f"""
    You are a credit appraisal AI. Analyze these document summaries:
    {user_context[:3000]}

    Based on the financial health and compliance shown, suggest exactly 3 Indian government schemes or bank loans this business is eligible for.
    
    Return ONLY a raw JSON array (no markdown). Format:
    [
        {{"name": "Scheme Name", "type": "Loan Type", "amount": "Max Amount", "roi": "Interest Rate", "reason": "Specific reason based on provided docs"}}
    ]
    """

    headers = {"Authorization": f"Bearer {OPENROUTER_API_KEY}", "Content-Type": "application/json"}
    payload = {
        "model": MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.2
    }

    try:
        response = requests.post(OPENROUTER_URL, headers=headers, json=payload)
        content = response.json()["choices"][0]["message"]["content"]
        content = content.replace("```json", "").replace("```", "").strip()
        return json.loads(content)
    except Exception as e:
        print(f"AI Error: {e}")
        return [
            {"name": "Mudra Yojana (Tarun)", "type": "Expansion", "amount": "₹10 Lakhs", "roi": "8.60%+", "reason": "Standard eligibility for established MSMEs."},
            {"name": "CGTMSE Scheme", "type": "Collateral-Free", "amount": "₹2 Crores", "roi": "8.50%", "reason": "Based on GST and IT compliance."},
            {"name": "SME Working Capital", "type": "Overdraft", "amount": "Based on Turnover", "roi": "9.00%", "reason": "Supported by cash flow in bank statements."}
        ]

def ask_llama_chat(user_message, user_context):
    if not OPENROUTER_API_KEY: return "Error: API Key missing."
    
    system_prompt = f"""
    You are a senior credit officer. Use this context to answer:
    {user_context}
    
    Rules:
    1. Be professional and definitive.
    2. Cite specific details from the context (e.g., "Your turnover of 50L...").
    3. Keep answers concise.
    4. If explaining a process, eligibility criteria, or financial concept, insert a visual aid tag like 

[Image of loan application flow chart]
 or 

[Image of credit score factors]
 at the relevant spot to help the user understand better.
    """
    
    headers = {"Authorization": f"Bearer {OPENROUTER_API_KEY}", "Content-Type": "application/json"}
    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message}
        ]
    }
    
    try:
        r = requests.post(OPENROUTER_URL, headers=headers, json=payload)
        return r.json()["choices"][0]["message"]["content"]
    except:
        return "I'm having trouble connecting to the credit server right now."

# --- User Loader ---
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# --- Routes ---

@app.route('/')
def home():
    return redirect(url_for('dashboard') if current_user.is_authenticated else url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password, password):
            login_user(user)
            return redirect(url_for('dashboard'))
        flash('Invalid credentials')
    return render_template('login.html') 

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        email = request.form.get('email')
        name = request.form.get('username')
        pwd = request.form.get('password')
        
        if User.query.filter_by(email=email).first():
            flash('Email exists')
            return redirect(url_for('login'))
        
        # Note: business_name will be plain text, but file paths/text will be encrypted automatically by models.py
        new_user = User(email=email, username=name, password=generate_password_hash(pwd), business_name="My Business")
        db.session.add(new_user)
        db.session.commit()
        login_user(new_user)
        return redirect(url_for('dashboard'))
    return render_template('signup.html') 

@app.route('/dashboard')
@login_required
def dashboard():
    docs_map = {
        'bank_statement': 'Bank Statement',
        'credit_report': 'Credit Report',
        'income_proof': 'Income Proof',
        'gst_report': 'GST Returns',
        'eligibility_report': 'Eligibility Check',
        'loan_statement': 'Loan Statement',
        'kyc_report': 'KYC Docs',
        'business_financials': 'Financials'
    }
    
    uploaded_count = 0
    context_text = ""
    
    # When we access 'getattr(current_user, ...)', models.py AUTOMATICALLY decrypts the data.
    # We don't need to manually decrypt here.
    for field in docs_map.keys():
        filename = getattr(current_user, f"{field}_file")
        if filename and filename != "Data Unreadable":
            uploaded_count += 1
            text = getattr(current_user, f"{field}_text")
            if text and text != "Data Unreadable":
                context_text += f"[{docs_map[field]}]: {text[:200]}...\n"
    
    suggestions = []
    if uploaded_count == 8:
        suggestions = get_ai_suggestions(context_text)

    return render_template('dashboard.html', 
                           name=current_user.username,
                           business=current_user.business_name,
                           user=current_user,
                           uploaded_count=uploaded_count,
                           missing_count=8 - uploaded_count,
                           readiness_score=int((uploaded_count/8)*100),
                           suggestions=suggestions)

@app.route('/upload', methods=['POST'])
@login_required
def upload_files():
    doc_fields = [
        'bank_statement', 'credit_report', 'income_proof', 'gst_report', 
        'eligibility_report', 'loan_statement', 'kyc_report', 'business_financials'
    ]
    
    files_processed = 0
    
    for field in doc_fields:
        file = request.files.get(field)
        if file and file.filename:
            fname = secure_filename(file.filename)
            unique_name = f"{field}_{uuid.uuid4().hex}_{fname}"
            
            # 1. Save Physical File (Standard FS save)
            save_path = os.path.join(app.config['UPLOAD_FOLDER'], unique_name)
            file.save(save_path)
            
            # 2. Update DB (Encryption happens automatically inside models.py)
            setattr(current_user, f"{field}_file", unique_name)
            
            # 3. OCR (Encryption happens automatically inside models.py)
            if is_image(unique_name):
                extracted = perform_ocr(save_path)
                setattr(current_user, f"{field}_text", extracted)
            
            files_processed += 1
            
    if files_processed > 0:
        db.session.commit()
        flash(f"Uploaded {files_processed} documents successfully.")
    else:
        flash("No files selected.")
        
    return redirect(url_for('dashboard'))

@app.route('/chat', methods=['POST'])
@login_required
def chat():
    data = request.json
    msg = data.get('message')
    
    context = ""
    fields = ['bank_statement', 'credit_report', 'income_proof', 'gst_report']
    for f in fields:
        # Accessing the property triggers the decryption in models.py
        txt = getattr(current_user, f"{f}_text")
        
        # Check for our models.py error message ("Data Unreadable")
        if txt and txt != "Data Unreadable": 
            context += f"{f.upper()}: {txt[:400]}\n"
        
    reply = ask_llama_chat(msg, context)
    return jsonify({"reply": reply})

@app.route('/download_chat', methods=['POST'])
@login_required
def download_chat():
    if not Document:
        return jsonify({"error": "Server does not support DOCX generation"}), 500

    data = request.json
    history = data.get('history', [])

    doc = Document()
    doc.add_heading(f'Credit Guide Chat Transcript - {current_user.business_name}', 0)

    for msg in history:
        role = msg.get('role', 'Unknown')
        content = msg.get('content', '')
        
        p = doc.add_paragraph()
        runner = p.add_run(f"{role}: ")
        runner.bold = True
        p.add_run(content)
        p.paragraph_format.space_after = 12

    f = BytesIO()
    doc.save(f)
    f.seek(0)

    return send_file(
        f, 
        as_attachment=True, 
        download_name=f'Chat_{uuid.uuid4().hex[:8]}.docx',
        mimetype='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    )

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

if __name__ == '__main__':
    with app.app_context():
        # WARNING: If you have an existing DB, delete it before running this.
        # The schema has changed to support encryption.
        db.create_all()
    app.run(debug=True, port=5000)