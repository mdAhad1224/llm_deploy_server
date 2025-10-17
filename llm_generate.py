# llm_generate.py
import os
from openai import OpenAI
from dotenv import load_dotenv
import json
import re

# Load environment variables
load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

def generate_app_files(brief: str, task_name: str):
    """
    Generate minimal app code using LLM (OpenAI v1.x)
    """
    prompt = f"""
    You are a code generator that builds small web apps.
    Task: {brief}
    Create a minimal static app (HTML + JS + CSS) that fulfills this.
    Include:
    - index.html (main)
    - README.md (explanation)
    Output must be pure JSON:
    {{
      "index.html": "<html>...</html>",
      "README.md": "# explanation..."
    }}
    """

    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=700,
            temperature=0.2
        )

        text = response.choices[0].message.content
        match = re.search(r'\{.*\}', text, flags=re.S)
        if match:
            files = json.loads(match.group(0))
        else:
            raise ValueError("No valid JSON found in model output.")

    except Exception as e:
        print(f"⚠️ LLM error: {e}")
        files = {
            "index.html": f"<html><body><h1>{task_name}</h1><p>{brief}</p></body></html>",
            "README.md": f"# {task_name}\nFallback app generated because of LLM error.\n\nBrief: {brief}"
        }

    return files
