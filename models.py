# models.py
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin

db = SQLAlchemy()

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(150), nullable=False)
    business_name = db.Column(db.String(150), nullable=True)
    
    # These must match the names in the 'document_types' list in app.py + '_file'
    aadhaar_file = db.Column(db.String(255), nullable=True)
    pan_file = db.Column(db.String(255), nullable=True)
    bank_passbook_file = db.Column(db.String(255), nullable=True)
    udyam_file = db.Column(db.String(255), nullable=True)
    community_cert_file = db.Column(db.String(255), nullable=True)
    birth_cert_file = db.Column(db.String(255), nullable=True)
    electricity_bill_file = db.Column(db.String(255), nullable=True)
    gst_reg_file = db.Column(db.String(255), nullable=True)