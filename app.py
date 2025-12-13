import os
import sys
import uuid
import requests
from dotenv import load_dotenv
from werkzeug.utils import secure_filename
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_login import LoginManager, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from models import db, User 

# --- OCR Import Setup ---
try:
    from easyocr import Reader
except ImportError:
    sys.path.append(os.path.abspath("EasyOCR"))
    from easyocr import Reader

# --- Chatbot Configuration ---
load_dotenv() 

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
MODEL = "meta-llama/llama-3-8b-instruct"

# --- App Configuration ---
app = Flask(__name__)
app.config['SECRET_KEY'] = 'your_super_secret_key'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

UPLOAD_FOLDER = 'static/uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'pdf'}

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# --- Initialize OCR Reader Globally ---
print("Initializing OCR Model... this may take a moment.")
ocr_reader = Reader(['en']) 
print("OCR Model Ready.")

# --- Helper Functions ---

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def is_image(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in {'png', 'jpg', 'jpeg'}

def perform_ocr(image_path):
    try:
        result = ocr_reader.readtext(image_path, detail=0)
        return " ".join(result)
    except Exception as e:
        print(f"OCR Error on {image_path}: {e}")
        return None

def ask_llama(user_message: str, user_context: str = ""):
    if not OPENROUTER_API_KEY:
        return "Error: API Key not configured."
        
    system_prompt = f"""
You are a senior Indian banking, MSME, and women-entrepreneurship credit consultant.
You have professional expertise in:
- RBI MSME lending norms
- Women entrepreneurship financing schemes
- Government-backed credit guarantee programs
- Bank credit appraisal and sanction procedures

You operate as a final authority, not as an assistant.

Response rules (MANDATORY):
- Speak in definitive, professional language.
- State eligibility as fact ONLY when supported by document data.
- Explicitly explain WHY the user qualifies using financial indicators from documents.
- Clearly name the applicable loan category and scheme.
- Clearly explain the bank-side application and sanction process.
- DO NOT use disclaimers or hedging language.
- DO NOT suggest consulting banks, advisors, or websites.
- DO NOT use phrases like "may be eligible", "please note", "depending on lender", or "recommend".
- DO NOT provide generic tips or advice.

Women entrepreneurship focus (MANDATORY):
- If the business is women-owned, prioritize women-specific schemes.
- Explain how Indian banking policy supports women entrepreneurs.
- Frame loans as empowerment and business upliftment instruments.

USER DOCUMENT CONTEXT:
{user_context}
"""




    HEADERS = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json"
    }
    
    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message}
        ],
        "temperature": 0.2,
        "max_tokens": 512
    }

    try:
        response = requests.post(OPENROUTER_URL, headers=HEADERS, json=payload)
        if response.status_code != 200:
            return f"Error {response.status_code}: {response.text}"
        data = response.json()
        return data["choices"][0]["message"]["content"]
    except Exception as e:
        return f"Error connecting to AI: {str(e)}"

# --- Initialize Extensions ---
db.init_app(app)
login_manager = LoginManager()
login_manager.login_view = 'login'
login_manager.init_app(app)

with app.app_context():
    db.create_all()

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# --- Routes ---

@app.route('/')
def home():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        username = request.form.get('username')
        business_name = request.form.get('business_name')
        email = request.form.get('email')
        password = request.form.get('password')

        user_exists = User.query.filter_by(email=email).first()
        if user_exists:
            flash('Email already registered. Please login.')
            return redirect(url_for('login'))

        hashed_password = generate_password_hash(password)
        new_user = User(
            username=username, 
            email=email, 
            password=hashed_password,
            business_name=business_name
        )

        db.session.add(new_user)
        db.session.commit()

        login_user(new_user)
        flash('Account created successfully!')
        return redirect(url_for('dashboard'))

    return render_template('signup.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')

        user = User.query.filter_by(email=email).first()

        if user and check_password_hash(user.password, password):
            login_user(user)
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid email or password')
            return redirect(url_for('login'))

    return render_template('login.html')

@app.route('/dashboard')
@login_required
def dashboard():
    return render_template('dashboard.html', 
                           name=current_user.username, 
                           business=current_user.business_name,
                           user=current_user)

@app.route('/upload_files', methods=['POST'])
@login_required
def upload_files():
    # --- UPDATED: The 8 specific required documents ---
    document_types = [
        'bank_statement', 
        'credit_report', 
        'income_proof', 
        'gst_report', 
        'eligibility_report', 
        'loan_statement', 
        'kyc_report', 
        'business_financials'
    ]
    
    files_uploaded = 0

    for doc_type in document_types:
        file = request.files.get(doc_type)
        
        if file and file.filename != '' and allowed_file(file.filename):
            original_filename = secure_filename(file.filename)
            file_extension = os.path.splitext(original_filename)[1]
            unique_filename = f"{doc_type}_{uuid.uuid4().hex}{file_extension}"
            
            # 1. Save File
            file_path = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
            file.save(file_path)
            
            # 2. Update DB Path
            db_file_col = f"{doc_type}_file"
            if hasattr(current_user, db_file_col):
                setattr(current_user, db_file_col, unique_filename)
                files_uploaded += 1
            
            # 3. Perform OCR
            if is_image(unique_filename):
                print(f"Scanning {doc_type} for text...")
                extracted_text = perform_ocr(file_path)
                
                # 4. Save Text to DB
                db_text_col = f"{doc_type}_text"
                if hasattr(current_user, db_text_col) and extracted_text:
                    setattr(current_user, db_text_col, extracted_text)
                    print(f"Saved text for {doc_type}.")
            
    if files_uploaded > 0:
        db.session.commit()
        flash(f'Successfully uploaded {files_uploaded} documents! Text extracted.')
    else:
        flash('No valid files were selected.')

    return redirect(url_for('dashboard'))

@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json()
    if not data or "message" not in data:
        return jsonify({"error": "Missing 'message' field"}), 400

    user_message = data["message"]
    
    context_parts = []
    # --- UPDATED: Context list for Chatbot ---
    docs_to_check = [
        'bank_statement', 
        'credit_report', 
        'income_proof', 
        'gst_report', 
        'eligibility_report', 
        'loan_statement', 
        'kyc_report', 
        'business_financials'
    ]
    
    for doc in docs_to_check:
        text_val = getattr(current_user, f"{doc}_text", None)
        if text_val:
            context_parts.append(f"{doc.upper().replace('_', ' ')} CONTENT: {text_val[:600]}...")
            
    full_context = "\n".join(context_parts) if context_parts else "No document text available yet."

    reply = ask_llama(user_message, full_context)

    return jsonify({"reply": reply})

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.')
    return redirect(url_for('login'))

if __name__ == '__main__':
    app.run(debug=True)