"""
GitHub Entegrasyonu — Workspace dosyalarını GitHub'a push eder.
"""
import os
import subprocess
from config import WORKSPACE_BASE

from config import GITHUB_TOKEN as _CFG_TOKEN, GITHUB_REPO as _CFG_REPO

GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", _CFG_TOKEN)
GITHUB_REPO = os.getenv("GITHUB_REPO", _CFG_REPO)


def is_configured() -> bool:
    return bool(GITHUB_TOKEN and GITHUB_REPO)


def push_workspace(workspace_path: str, task_name: str) -> tuple[bool, str]:
    """
    Workspace klasörünü GitHub'a push et.
    Returns: (success: bool, message: str)
    """
    if not is_configured():
        return False, "GitHub token veya repo ayarlanmamış. GITHUB_TOKEN ve GITHUB_REPO env var gerekli."

    try:
        # Workspace adını al
        folder_name = os.path.basename(workspace_path)
        repo_url = f"https://{GITHUB_TOKEN}@github.com/{GITHUB_REPO}.git"

        # Geçici bir git işlemi için workspaces dizininde çalış
        workspaces_dir = WORKSPACE_BASE

        # İlk kez: git init kontrolü
        git_dir = os.path.join(workspaces_dir, ".git")
        if not os.path.exists(git_dir):
            subprocess.run(["git", "init"], cwd=workspaces_dir, check=True, capture_output=True)
            subprocess.run(
                ["git", "remote", "add", "origin", repo_url],
                cwd=workspaces_dir, check=True, capture_output=True
            )

        # Remote URL güncelle (token değişmiş olabilir)
        subprocess.run(
            ["git", "remote", "set-url", "origin", repo_url],
            cwd=workspaces_dir, capture_output=True
        )

        # Sadece bu workspace'i ekle
        subprocess.run(
            ["git", "add", folder_name],
            cwd=workspaces_dir, check=True, capture_output=True
        )

        # Commit
        result = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=workspaces_dir, capture_output=True, text=True
        )
        if not result.stdout.strip():
            return True, "Değişiklik yok, push atlandı."

        subprocess.run(
            ["git", "commit", "-m", f"feat: {task_name} [{folder_name}]"],
            cwd=workspaces_dir, check=True, capture_output=True,
            env={**os.environ, "GIT_AUTHOR_NAME": "Cony Agent", "GIT_AUTHOR_EMAIL": "cony@agent.ai",
                 "GIT_COMMITTER_NAME": "Cony Agent", "GIT_COMMITTER_EMAIL": "cony@agent.ai"}
        )

        # Push
        subprocess.run(
            ["git", "push", "-u", "origin", "main", "--force"],
            cwd=workspaces_dir, check=True, capture_output=True
        )

        return True, f"✅ GitHub'a push edildi: `{GITHUB_REPO}`"

    except subprocess.CalledProcessError as e:
        err = e.stderr.decode() if e.stderr else str(e)
        return False, f"Git hatası: {err[:200]}"
    except Exception as e:
        return False, f"Hata: {str(e)}"
