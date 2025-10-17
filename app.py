# app.py
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from dotenv import load_dotenv
import os
import json
from llm_generate import generate_app_files
from github_manager import create_repo_and_publish
import requests
from tenacity import retry, wait_exponential, stop_after_attempt

# Load env vars
load_dotenv()
SECRET = os.getenv("SECRET")

app = FastAPI()

class TaskRequest(BaseModel):
    email: str
    secret: str
    task: str
    round: int
    nonce: str
    brief: str
    checks: list = []
    evaluation_url: str
    attachments: list = []

@app.get("/")
def home():
    return {"status": "Server running ✅"}

@retry(wait=wait_exponential(multiplier=2, min=2, max=30), stop=stop_after_attempt(3))
def notify_evaluator(evaluation_url: str, payload: dict):
    """
    Sends repo details to evaluator with retry
    """
    print("📡 Sending repo details to evaluator...")
    resp = requests.post(evaluation_url, json=payload, timeout=15)
    if resp.status_code != 200:
        raise Exception(f"Evaluator returned {resp.status_code}: {resp.text}")
    print("✅ Evaluator notified successfully!")
    return resp.status_code

@app.post("/api-endpoint")
async def handle_task(req: Request):
    """
    Main endpoint — IITM evaluator hits this URL with a JSON request
    """
    data = await req.json()
    try:
        task_req = TaskRequest(**data)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid JSON: {e}")

    # Verify secret
    if task_req.secret != SECRET:
        raise HTTPException(status_code=403, detail="Invalid secret ❌")

    print(f"\n🚀 Received new task: {task_req.task} (round {task_req.round})")
    print(f"📧 From: {task_req.email}")
    print(f"🧠 Brief: {task_req.brief[:100]}...")

    # Generate app code
    code_files = generate_app_files(task_req.brief, task_req.task)
    print("✅ LLM generated app files")

    # Deploy on GitHub Pages
    repo_meta = create_repo_and_publish(task_req.task, code_files)

    # Prepare evaluation payload
    payload = {
        "email": task_req.email,
        "task": task_req.task,
        "round": task_req.round,
        "nonce": task_req.nonce,
        "repo_url": repo_meta["repo_url"],
        "commit_sha": repo_meta["commit_sha"],
        "pages_url": repo_meta["pages_url"]
    }

    try:
        notify_evaluator(task_req.evaluation_url, payload)
    except Exception as e:
        print(f"⚠️ Failed to notify evaluator: {e}")
        return JSONResponse(content={"status": "repo_created_but_notify_failed", "repo": repo_meta})

    return JSONResponse(content={"status": "ok", "repo": repo_meta})
