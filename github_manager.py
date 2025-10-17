# github_manager.py
import os
import time
import tempfile
from github import Github
import git
import requests
from dotenv import load_dotenv
from tenacity import retry, stop_after_attempt, wait_exponential

# Load .env values
load_dotenv()
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")

if not GITHUB_TOKEN:
    raise Exception("❌ GITHUB_TOKEN missing in .env file")

gh = Github(GITHUB_TOKEN)

@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=2, min=2, max=15))
def create_repo_and_publish(task_name: str, code_files: dict):
    """
    Creates a new GitHub repo, pushes code, enables GitHub Pages.
    Retries up to 3 times if any connection/timeout error occurs.
    """
    user = gh.get_user()
    repo_name = f"{task_name.replace(' ', '-')}-{os.urandom(2).hex()}"
    print(f"🕐 Creating repo: {repo_name} (please wait 10–20 sec)")

    # Try to create the repo (auto-retry if timeout)
    try:
        repo = user.create_repo(repo_name, private=False, description=f"Auto-generated repo for {task_name}")
    except Exception as e:
        print(f"⚠️ GitHub API error, retrying... ({e})")
        raise e

    # Save generated files to a temp folder
    tmpdir = tempfile.mkdtemp()
    for filename, content in code_files.items():
        path = os.path.join(tmpdir, filename)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)

    # Add MIT LICENSE if not present
    license_path = os.path.join(tmpdir, "LICENSE")
    with open(license_path, "w", encoding="utf-8") as f:
        f.write("MIT License\n\nPermission is hereby granted...")

    # Initialize Git and push files
    repo_url_with_token = repo.clone_url.replace("https://", f"https://{GITHUB_TOKEN}@")
    git_repo = git.Repo.init(tmpdir)
    git_repo.git.add(A=True)
    git_repo.index.commit("Initial commit (auto-generated)")
    origin = git_repo.create_remote("origin", repo_url_with_token)
    origin.push(refspec="HEAD:refs/heads/main")

    # Enable GitHub Pages
    api_url = f"https://api.github.com/repos/{user.login}/{repo_name}/pages"
    payload = {"source": {"branch": "main", "path": "/"}}
    headers = {"Authorization": f"token {GITHUB_TOKEN}", "Accept": "application/vnd.github+json"}
    try:
        requests.post(api_url, json=payload, headers=headers, timeout=20)
    except requests.exceptions.RequestException as e:
        print(f"⚠️ Pages enable error: {e} (ignored)")

    commit_sha = git_repo.head.commit.hexsha
    repo_url = f"https://github.com/{user.login}/{repo_name}"
    pages_url = f"https://{user.login}.github.io/{repo_name}/"

    print(f"✅ Repo created: {repo_url}")
    print(f"🌐 Pages URL: {pages_url}")

    return {"repo_url": repo_url, "commit_sha": commit_sha, "pages_url": pages_url}
