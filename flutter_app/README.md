# flutter_app

A new Flutter project.

## Getting Started

This project is a starting point for a Flutter application.

A few resources to get you started if this is your first Flutter project:

- [Learn Flutter](https://docs.flutter.dev/get-started/learn-flutter)
- [Write your first Flutter app](https://docs.flutter.dev/get-started/codelab)
- [Flutter learning resources](https://docs.flutter.dev/reference/learning-resources)

For help getting started with Flutter development, view the
[online documentation](https://docs.flutter.dev/), which offers tutorials,
samples, guidance on mobile development, and a full API reference.


# Fraud Detection Insurance App

An AI-powered insurance fraud detection application that analyzes vehicle damage images and insurance claim documents to help identify potentially fraudulent claims.

## 🚀 Setup & Installation

Follow the steps below to set up and run the project locally.

---

## 1. Install Required Software

Make sure the following software is installed on your computer:

- Git
- Python 3.13
- Flutter SDK
- Android Studio
- Tesseract OCR

After installing Git, Python, Flutter, and Android Studio, open a **new PowerShell window**.

### Verify the installations

Run:

```powershell
git --version
python --version
flutter --version
adb --version
2. Install Tesseract OCR

Tesseract OCR is used for extracting text from scanned documents and PDFs.

Install Tesseract using PowerShell:

winget install --id UB-Mannheim.TesseractOCR --exact --accept-package-agreements --accept-source-agreements

Close PowerShell, open it again, and verify the installation:

tesseract --version

You should see a Tesseract version such as:

tesseract 5.x.x
3. Download the Project

Clone the GitHub repository:

cd C:\Users\<YOUR_USERNAME>

git clone https://github.com/ketkigaikwad5012-droid/fraud-detection-insurance-app.git

cd fraud-detection-insurance-app

Replace <YOUR_USERNAME> with your Windows username.

4. Create the Python Virtual Environment

Create a Python virtual environment using Python 3.13:

py -3.13 -m venv .venv
Activate the virtual environment
.\.venv\Scripts\Activate.ps1

If PowerShell blocks activation, run:

Set-ExecutionPolicy -Scope CurrentUser RemoteSigned

Then activate the environment again:

.\.venv\Scripts\Activate.ps1
5. Install Backend Dependencies

Move into the backend directory:

cd backend

Upgrade pip:

python -m pip install --upgrade pip

Install the required dependencies:

pip install -r requirements.txt

The backend uses packages including:

FastAPI
PyTorch
Transformers
PyMuPDF
Pillow
pytesseract
EasyOCR
SQLAlchemy
Other fraud-analysis dependencies

Note: spaCy and a spaCy model are not required for the current project setup.

6. Create the Backend Environment File

Inside the backend directory, copy the example environment file:

Copy-Item .env.example .env

Open the .env file:

notepad .env

At minimum, configure a secure secret key:

SECRET_KEY=change-this-to-a-long-random-secret

If Tesseract is not detected automatically through PATH, add:

TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe

Save and close the file.

Important: Never commit the real .env file to GitHub.
The .env file contains local configuration and secrets.

7. Start the Backend

Make sure you are inside the backend directory.

Run:

uvicorn main:app --host 0.0.0.0 --port 8000

Keep this PowerShell window open while running the application.

Check the backend

Open the following URL in your browser:

http://127.0.0.1:8000/docs

The FastAPI Swagger documentation should appear.

8. Prepare Flutter

Open a second PowerShell window.

Navigate to the Flutter application:

cd C:\Users\<YOUR_USERNAME>\fraud-detection-insurance-app\flutter_app

Check the Flutter installation:

flutter doctor

Resolve any items marked with a red X.

Then install Flutter packages:

flutter pub get

Check connected devices:

flutter devices
9. Run on an Android Emulator

Start an Android emulator using Android Studio.

Then navigate to the Flutter application:

cd C:\Users\<YOUR_USERNAME>\fraud-detection-insurance-app\flutter_app

Run:

flutter run

For an Android emulator, the backend can usually be accessed through:

http://10.0.2.2:8000
10. Run on a Physical Android Phone

Enable the following on your Android phone:

Developer Options
USB Debugging

Connect your phone to the computer using USB.

Check that the phone is detected:

adb devices

The phone should appear in the device list.

USB Port Forwarding

Run:

adb reverse tcp:8000 tcp:8000

Then navigate to the Flutter application:

cd C:\Users\<YOUR_USERNAME>\fraud-detection-insurance-app\flutter_app

Run:

flutter run

With adb reverse, the phone can access the backend through:

http://127.0.0.1:8000

This is the easiest setup for testing on a physical Android device.

📱 Network Alternative

If adb reverse is not being used, the phone and computer must be connected to the same Wi-Fi network.

In that case, configure the computer's local IP address in:

flutter_app/lib/services/api_service.dart

For example:

http://YOUR_COMPUTER_IP:8000
🧠 Project Components

The application consists of:

Flutter frontend
FastAPI backend
Vehicle damage image analysis
AI/ML fraud detection
Insurance claim analysis
PDF/document processing
Tesseract OCR
Text analysis
Risk scoring
Fraud detection rules
Database-backed claim management
🔐 Security Notes

Never commit sensitive information such as:

.env
API keys
Passwords
Secret keys
Database credentials
Private certificates

The real .env file should remain local.

Use .env.example to document required environment variables without exposing their actual values.

🛠️ Troubleshooting
Tesseract is not detected

Verify:

tesseract --version

If it is installed but not detected, configure:

TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe
Backend is not accessible

Make sure the backend is running:

uvicorn main:app --host 0.0.0.0 --port 8000

Then check:

http://127.0.0.1:8000/docs
Flutter dependencies are missing

Run:

flutter pub get
Check connected Android devices
flutter devices

or:

adb devices
▶️ Quick Start

Once everything is installed, you generally need two PowerShell windows.

Terminal 1 — Backend
cd fraud-detection-insurance-app\backend

.\..\ .venv\Scripts\Activate.ps1

uvicorn main:app --host 0.0.0.0 --port 8000
Terminal 2 — Flutter
cd fraud-detection-insurance-app\flutter_app

flutter pub get

flutter run

Make sure the backend is running before starting the Flutter application.


### ⚠️ One tiny correction I made

I changed the setup into a cleaner README format rather than copying the screenshots word-for-word. Also, **keep `.env` out of GitHub**—especially because your repository contains a `SECRET_KEY` configuration.

One thing I would also change in your original instructions: the quick-start backend activation command should be:

```powershell
cd fraud-detection-insurance-app
.\.venv\Scripts\Activate.ps1
cd backend
uvicorn main:app --host 0.0.0.0 --port 8000
