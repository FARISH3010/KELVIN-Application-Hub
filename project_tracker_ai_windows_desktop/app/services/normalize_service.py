import re

NORMALIZATION_MAP = {

    "login api": "User Login API",

    "user login api": "User Login API",

    "registration api": "User Registration API",

    "user registration api": "User Registration API",

    "dashboard": "Dashboard Module",

    "dashboard module": "Dashboard Module",

    "forgot password": "Forgot Password Module",

    "forgot password module": "Forgot Password Module",

    "deployment": "Deployment",

    "deployment pending": "Deployment",

    "testing": "Testing",

    "monitoring": "Monitoring",

    "security testing": "Security Testing",

}


def normalize_task_name(task_name):

    if not task_name:
        return ""

    task = task_name.strip().lower()

    task = re.sub(r"\s+", " ", task)

    normalized = NORMALIZATION_MAP.get(
    task,
    task_name.strip()
)
    return normalized.title()