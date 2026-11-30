import json
import logging
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

from app.config import GEMINI_API_KEY
from app.ai.prompt import SYSTEM_PROMPT

client = None


def get_client():
    global client
    if client is None:
        if not GEMINI_API_KEY:
            raise RuntimeError("GEMINI_API_KEY is missing.")
        client = genai.Client(api_key=GEMINI_API_KEY)
    return client


# --- Response Schemas ---
class ProjectAnalysisResponse(BaseModel):
    status: str = Field(description="'success' or 'error'")
    summary: str = Field(description="Summary of progress and updates")
    tasks_completed: list[str] = Field(default_factory=list)
    pending_tasks: list[str] = Field(default_factory=list)
    blockers: list[str] = Field(default_factory=list)


class RoleEvaluationResponse(BaseModel):
    user_name: str = Field(description="Name of the team member")
    role: str = Field(description="Designated role of the team member")
    yesterday_summary: str = Field(description="Concise summary of work done yesterday")
    today_summary: str = Field(description="Concise summary of work done today")
    role_alignment_analysis: str = Field(description="Analysis of progress compared to yesterday based on assigned role")
    status: str = Field(description="'On Track', 'Needs Attention', 'Blocked', or 'No Progress'")
    key_achievements: list[str] = Field(default_factory=list)
    blockers: list[str] = Field(default_factory=list)


# --- Analysis Functions ---
def analyze_project(
    project_name: str,
    deadline: str,
    yesterday_report: str,
    today_message: str,
) -> dict:
    prompt = f"""
{SYSTEM_PROMPT}

Project:
{project_name}

Deadline:
{deadline}

Yesterday Report:
{yesterday_report}

Today's Message:
{today_message}
"""

    text = ""
    try:
        response = get_client().models.generate_content(
            model="gemini-3.5-flash",
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=ProjectAnalysisResponse,
                temperature=0.2,
            ),
        )

        text = (response.text or "").strip()
        return json.loads(text)

    except json.JSONDecodeError as e:
        logging.error(f"Failed to parse JSON response from Gemini: {e}")
        return {
            "status": "error",
            "message": "Invalid JSON response from AI model",
            "raw_text": text
        }
    except Exception as e:
        logging.error(f"Error calling Gemini API: {e}")
        return {
            "status": "error",
            "message": str(e)
        }


def evaluate_role_progress(
    user_name: str,
    user_role: str,
    today_text: str,
    yesterday_text: str = None
) -> dict:
    """Evaluates individual performance comparing today vs yesterday based on role."""
    prompt = f"""
You are an expert Project Manager. Evaluate the daily progress of team member '{user_name}'.

Role & Responsibilities:
{user_role}

--- YESTERDAY'S WORK ---
{yesterday_text if yesterday_text else "No previous task log available."}

--- TODAY'S WORK ---
{today_text}

Analyze what {user_name} completed yesterday versus today based on their role ({user_role}).
Determine if their progress aligns with their responsibilities and evaluate whether they are On Track, Blocked, or Stalled.
"""

    try:
        response = get_client().models.generate_content(
            model="gemini-3.5-flash",
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=RoleEvaluationResponse,
                temperature=0.2,
            ),
        )
        return json.loads((response.text or "").strip())
    except Exception as e:
        logging.error(f"Error in evaluate_role_progress for {user_name}: {e}")
        return {
            "user_name": user_name,
            "role": user_role,
            "yesterday_summary": "Error fetching log",
            "today_summary": today_text,
            "role_alignment_analysis": f"Failed evaluation due to error: {str(e)}",
            "status": "Needs Attention",
            "key_achievements": [],
            "blockers": []
        }
    
