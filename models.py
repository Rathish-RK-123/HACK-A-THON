from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin

db = SQLAlchemy()

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(150), nullable=False)
    business_name = db.Column(db.String(150), nullable=True)
    
    # --- File Path Columns (The 8 Specific Requirements) ---
    bank_statement_file = db.Column(db.String(255), nullable=True)
    credit_report_file = db.Column(db.String(255), nullable=True)
    income_proof_file = db.Column(db.String(255), nullable=True)
    gst_report_file = db.Column(db.String(255), nullable=True)
    eligibility_report_file = db.Column(db.String(255), nullable=True) # Bank's Internal Eligibility
    loan_statement_file = db.Column(db.String(255), nullable=True)     # Loan Account Statement
    kyc_report_file = db.Column(db.String(255), nullable=True)         # KYC Verification
    business_financials_file = db.Column(db.String(255), nullable=True) # MSME/Business Reports

    # --- OCR Text Columns (For Chatbot Context) ---
    bank_statement_text = db.Column(db.Text, nullable=True)
    credit_report_text = db.Column(db.Text, nullable=True)
    income_proof_text = db.Column(db.Text, nullable=True)
    gst_report_text = db.Column(db.Text, nullable=True)
    eligibility_report_text = db.Column(db.Text, nullable=True)
    loan_statement_text = db.Column(db.Text, nullable=True)
    kyc_report_text = db.Column(db.Text, nullable=True)
    business_financials_text = db.Column(db.Text, nullable=True)