# HACK-A-THONREADME.md
Markdown

# 🏦 AI-Powered Credit Appraisal System

**A Hackathon project automating MSME loan eligibility checks using OCR, AES Encryption, and LLM-based financial analysis.**

## 📖 Overview

This is a Flask-based web application designed to help small business owners and credit officers streamline the loan application process. It allows users to securely upload financial documents, extracts data using **Optical Character Recognition (OCR)**, encrypts sensitive data at rest, and uses **Meta Llama 3 (via OpenRouter)** to provide instant loan scheme recommendations and an interactive credit counseling chat.

## 🚀 Key Features

* **🔐 Military-Grade Security:** * User documents and extracted text are encrypted using **AES (Advanced Encryption Standard)** before being stored in the SQLite database.
    * Files are securely named and stored.
* **👁️ On-Device OCR:** * Integrated **EasyOCR** to automatically extract text from uploaded images (Bank Statements, GST Reports, etc.).
    * Includes a fallback mechanism to load local OCR libraries if system installation fails.
* **🤖 AI Financial Analyst:** * Powered by **Llama-3-8b-instruct** (via OpenRouter).
    * Analyzes unstructured document data to suggest 3 specific government schemes or bank loans.
    * Context-aware Chatbot acting as a "Senior Credit Officer."
* **📄 Report Generation:** * Export the entire AI counseling chat history to a formatted `.docx` file for record-keeping.

## 🛠️ Tech Stack

* **Backend:** Python 3.10+, Flask
* **Database:** SQLite, SQLAlchemy
* **AI/LLM:** OpenRouter API (Meta Llama 3)
* **OCR:** EasyOCR, PyTorch
* **Security:** Werkzeug (Hashing), Custom AES Encryption
* **Frontend:** HTML5, CSS3 (Jinja2 Templates)

## 📂 Project Structure

```text
HACK-A-THON/
├── static/
│   └── uploads/        # Stores encrypted/securely named user files
├── templates/          # HTML files (login, dashboard, signup)
├── EasyOCR/            # (Optional) Local fallback for OCR library
├── instance/           # Contains database.db
├── app.py              # Main Flask application logic
├── models.py           # Database models & AES Encryption logic
├── .env                # API Keys and Secrets
└── requirements.txt    # Python dependencies
⚙️ Installation & Setup
1. Clone the Repository
Bash

git clone <repository-url>
cd HACK-A-THON
2. Create a Virtual Environment
Bash

python -m venv venv
# Windows
venv\Scripts\activate
# Mac/Linux
source venv/bin/activate
3. Install Dependencies
Bash

pip install flask flask-login flask-sqlalchemy python-dotenv requests python-docx easyocr
Note: EasyOCR requires PyTorch. If you are on a non-GPU machine, it will default to CPU mode.

4. Configure Environment Variables
Create a file named .env in the root directory and add the following:

Ini, TOML

# Critical for Security (Must match the key used in models.py)
AES_SECRET_KEY=your_super_secret_aes_key_here

# For AI Features
OPENROUTER_API_KEY=your_openrouter_api_key_here
5. Initialize the Database
The application is configured to create the database automatically on the first run. Warning: If you change the encryption key in .env, previous data in database.db will become unreadable.

6. Run the Application
Bash

python app.py
Access the app at: http://127.0.0.1:5000

💡 Usage Guide
Sign Up: Create an account with your Business Name.

Dashboard: You will see slots for 8 specific documents (Bank Statement, KYC, etc.).

Upload: Upload an image (.png, .jpg) of a document.

The system will pause briefly to perform OCR.

AI Analysis: Once all docs are uploaded (or partially uploaded), the AI suggests loans.

Chat: Use the chatbox to ask questions like "Why was my loan rejected?" or "How can I improve my ROI?".

Download: Click "Download Chat" to get a Word document of your conversation.

⚠️ Troubleshooting
OCR Errors: If you see "OCR Library not available," ensure easyocr is installed or the EasyOCR folder is present in the root.

API Errors: If the AI replies with demo data, check your OPENROUTER_API_KEY in .env.

Login Issues: If you restart the server and cannot login, check if instance/database.db is locked or corrupted.