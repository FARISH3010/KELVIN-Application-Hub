import os
from dotenv import load_dotenv
from app.runtime_paths import PROJECT_ROOT

load_dotenv(PROJECT_ROOT / ".env")
load_dotenv()

API_ID = os.getenv("API_ID")
API_HASH = os.getenv("API_HASH")
PHONE = os.getenv("PHONE")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GMAIL_USER = os.getenv("GMAIL_USER")
GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD")
REPORT_RECIPIENT_EMAIL = os.getenv("REPORT_RECIPIENT_EMAIL")

TEAM_ROLES = {
    "Ammar": "AI Engineer (Focus: Automation, LLM Pipelines, API Integrations, Reporting)",
    "Hamdhan": "Frontend / Mobile App Developer (Focus: Android, UI/UX Layouts, Client APIs)",
    "Sarah": "Backend Engineer (Focus: Databases, Microservices, Security, Endpoints)"
}
