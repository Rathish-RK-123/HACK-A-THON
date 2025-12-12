import os
import uuid
import requests  # <--- Added for Chatbot
from dotenv import load_dotenv # <--- Added for loading API Key
from werkzeug.utils import secure_filename
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_login import LoginManager, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from models import db, User 

# --- Chatbot Configuration ---
load_dotenv() # Load environment variables from .env file

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
MODEL = "meta-llama/llama-3-8b-instruct"

# --- App Configuration ---
app = Flask(__name__)
app.config['SECRET_KEY'] = 'your_super_secret_key'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# File Upload Configuration
UPLOAD_FOLDER = 'static/uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'pdf'}

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# --- Helper Functions ---

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def ask_llama(user_message: str):
    """Helper function to query the OpenRouter API"""
    if not OPENROUTER_API_KEY:
        return "Error: API Key not configured."
        
    HEADERS = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json"
    }
    
    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": "You are a friendly financial assistant helping a user with credit readiness."},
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
    document_types = [
        'aadhaar', 'pan', 'bank_passbook', 'udyam', 
        'community_cert', 'birth_cert', 'electricity_bill', 'gst_reg'
    ]
    
    files_uploaded = 0

    for doc_type in document_types:
        file = request.files.get(doc_type)
        
        if file and file.filename != '' and allowed_file(file.filename):
            original_filename = secure_filename(file.filename)
            file_extension = os.path.splitext(original_filename)[1]
            unique_filename = f"{doc_type}_{uuid.uuid4().hex}{file_extension}"
            
            file_path = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
            file.save(file_path)
            
            db_column = f"{doc_type}_file"
            if hasattr(current_user, db_column):
                setattr(current_user, db_column, unique_filename)
                files_uploaded += 1
            else:
                print(f"Warning: Column {db_column} not found in User model")

    if files_uploaded > 0:
        db.session.commit()
        flash(f'Successfully uploaded {files_uploaded} documents!')
    else:
        flash('No valid files were selected or file type not allowed.')

    return redirect(url_for('dashboard'))

# --- NEW CHAT ROUTE ---
@app.route("/chat", methods=["POST"])
def chat():
    """Endpoint to handle chat messages from dashboard"""
    data = request.get_json()
    if not data or "message" not in data:
        return jsonify({"error": "Missing 'message' field"}), 400

    user_message = data["message"]
    # Pass the message to the AI helper function
    reply = ask_llama(user_message)

    return jsonify({"reply": reply})

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.')
    return redirect(url_for('login'))

if __name__ == '__main__':
    app.run(debug=True)