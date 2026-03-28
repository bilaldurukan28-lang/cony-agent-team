import os
import re
import json
from datetime import datetime
from config import WORKSPACE_BASE


def slugify(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r'[^\w\s-]', '', text, flags=re.UNICODE)
    text = re.sub(r'[\s_-]+', '-', text)
    return text[:40]


def create_workspace(task_name: str) -> str:
    """Create a timestamped workspace folder and return its path."""
    os.makedirs(WORKSPACE_BASE, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    slug = slugify(task_name)
    path = os.path.join(WORKSPACE_BASE, f"{stamp}-{slug}")
    os.makedirs(path, exist_ok=True)

    # Write task metadata
    meta = {
        "task": task_name,
        "created_at": datetime.now().isoformat(),
        "agents": [],
        "status": "in_progress",
    }
    with open(os.path.join(path, "task.json"), "w") as f:
        json.dump(meta, f, indent=2, ensure_ascii=False)

    return path


def write_file(workspace: str, filename: str, content: str) -> str:
    """Write a file in the workspace."""
    filepath = os.path.join(workspace, filename)
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)
    return filepath


def read_file(workspace: str, filename: str) -> str:
    """Read a file from the workspace."""
    filepath = os.path.join(workspace, filename)
    if os.path.exists(filepath):
        with open(filepath, "r", encoding="utf-8") as f:
            return f.read()
    return ""


def list_files(workspace: str) -> list:
    """List all files in the workspace."""
    result = []
    for root, dirs, files in os.walk(workspace):
        dirs[:] = [d for d in dirs if not d.startswith('.')]
        for f in files:
            rel = os.path.relpath(os.path.join(root, f), workspace)
            result.append(rel)
    return result


def get_workspace_path(name: str) -> str:
    """Return full path for a workspace by folder name."""
    return os.path.join(WORKSPACE_BASE, name)


def list_workspaces() -> list:
    """List all workspaces with metadata."""
    if not os.path.exists(WORKSPACE_BASE):
        return []
    workspaces = []
    for folder in sorted(os.listdir(WORKSPACE_BASE), reverse=True):
        path = os.path.join(WORKSPACE_BASE, folder)
        if not os.path.isdir(path):
            continue
        meta_path = os.path.join(path, "task.json")
        if os.path.exists(meta_path):
            with open(meta_path) as f:
                meta = json.load(f)
            workspaces.append({
                "folder": folder,
                "path": path,
                "task": meta.get("task", folder),
                "status": meta.get("status", "?"),
                "agents": meta.get("agents", []),
                "created_at": meta.get("created_at", ""),
            })
    return workspaces


def update_status(workspace: str, status: str, agents_used: list = None):
    meta_path = os.path.join(workspace, "task.json")
    if os.path.exists(meta_path):
        with open(meta_path) as f:
            meta = json.load(f)
        meta["status"] = status
        meta["updated_at"] = datetime.now().isoformat()
        if agents_used:
            meta["agents"] = agents_used
        with open(meta_path, "w") as f:
            json.dump(meta, f, indent=2, ensure_ascii=False)
