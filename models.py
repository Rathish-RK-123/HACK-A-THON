import os
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from sqlalchemy.types import TypeDecorator, String, Text
from cryptography.fernet import Fernet

db = SQLAlchemy()

# --- AES Encryption Setup ---
# We retrieve the key from environment variables for security.
# If not found, we generate a temporary one (Warning: Data will be lost on restart if key changes!)
def get_encryption_key():
    key = os.environ.get("AES_SECRET_KEY")
    if not key:
        # For development only. In production, this MUST be fixed in .env
        print("WARNING: AES_SECRET_KEY not found in env. Using temporary key.")
        return Fernet.generate_key() 
    return key.encode() if isinstance(key, str) else key

class EncryptedType(TypeDecorator):
    """
    Custom TypeDecorator that encrypts data before saving to DB
    and decrypts it when retrieving from DB.
    Uses AES-128 via Fernet.
    """
    impl = Text  # Storing as Text to accommodate base64 ciphertext expansion

    cache_ok = True

    def process_bind_param(self, value, dialect):
        """Encrypts the value before entering the database."""
        if not value:
            return None
        try:
            cipher_suite = Fernet(get_encryption_key())
            # Encrypt: String -> Bytes -> Encrypted Bytes -> String
            encrypted_value = cipher_suite.encrypt(value.encode('utf-8'))
            return encrypted_value.decode('utf-8')
        except Exception as e:
            print(f"Encryption Error: {e}")
            return None

    def process_result_value(self, value, dialect):
        """Decrypts the value after retrieving from database."""
        if not value:
            return None
        try:
            cipher_suite = Fernet(get_encryption_key())
            # Decrypt: String -> Bytes -> Decrypted Bytes -> String
            decrypted_value = cipher_suite.decrypt(value.encode('utf-8'))
            return decrypted_value.decode('utf-8')
        except Exception as e:
            print(f"Decryption Error: {e}")
            return "Data Unreadable"

# --- User Model ---

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), nullable=False)
    # Email is usually NOT encrypted so you can search/filter by it easily during login
    email = db.Column(db.String(150), unique=True, nullable=False) 
    password = db.Column(db.String(150), nullable=False)
    business_name = db.Column(db.String(150), nullable=True)
    
    # --- File Path Columns (Encrypted) ---
    # We change db.String to EncryptedType
    bank_statement_file = db.Column(EncryptedType, nullable=True)
    credit_report_file = db.Column(EncryptedType, nullable=True)
    income_proof_file = db.Column(EncryptedType, nullable=True)
    gst_report_file = db.Column(EncryptedType, nullable=True)
    eligibility_report_file = db.Column(EncryptedType, nullable=True) 
    loan_statement_file = db.Column(EncryptedType, nullable=True)     
    kyc_report_file = db.Column(EncryptedType, nullable=True)         
    business_financials_file = db.Column(EncryptedType, nullable=True) 

    # --- OCR Text Columns (Encrypted) ---
    # We change db.Text to EncryptedType
    bank_statement_text = db.Column(EncryptedType, nullable=True)
    credit_report_text = db.Column(EncryptedType, nullable=True)
    income_proof_text = db.Column(EncryptedType, nullable=True)
    gst_report_text = db.Column(EncryptedType, nullable=True)
    eligibility_report_text = db.Column(EncryptedType, nullable=True)
    loan_statement_text = db.Column(EncryptedType, nullable=True)
    kyc_report_text = db.Column(EncryptedType, nullable=True)
    business_financials_text = db.Column(EncryptedType, nullable=True)