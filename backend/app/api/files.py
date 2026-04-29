import os
import uuid
import json
from datetime import datetime, timedelta
from fastapi import APIRouter, UploadFile, File, HTTPException
from typing import Optional

router = APIRouter(prefix="/files", tags=["files"])

UPLOAD_DIR = os.path.join(os.path.dirname(__file__), "..", "uploads")
SESSION_FILES_DIR = os.path.join(os.path.dirname(__file__), "..", "memory_files", "session_files")

os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(SESSION_FILES_DIR, exist_ok=True)


def get_session_file_map_path(session_id: str) -> str:
    return os.path.join(SESSION_FILES_DIR, f"{session_id}_files.json")


def load_session_file_map(session_id: str) -> dict:
    map_path = get_session_file_map_path(session_id)
    if os.path.exists(map_path):
        try:
            with open(map_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except:
            pass
    return {"files": []}


def save_session_file_map(session_id: str, file_map: dict):
    map_path = get_session_file_map_path(session_id)
    os.makedirs(os.path.dirname(map_path), exist_ok=True)
    with open(map_path, "w", encoding="utf-8") as f:
        json.dump(file_map, f, ensure_ascii=False, indent=2)


@router.post("/upload")
async def upload_file(
    file: UploadFile = File(...),
    session_id: Optional[str] = None
):
    try:
        file_id = str(uuid.uuid4())
        ext = os.path.splitext(file.filename)[1] if file.filename else ""
        stored_filename = f"{file_id}{ext}"
        file_path = os.path.join(UPLOAD_DIR, stored_filename)

        content = await file.read()
        with open(file_path, "wb") as f:
            f.write(content)

        file_info = {
            "file_id": file_id,
            "original_name": file.filename,
            "stored_path": file_path,
            "stored_filename": stored_filename,
            "size": len(content),
            "upload_time": datetime.now().isoformat(),
            "mime_type": file.content_type or "application/octet-stream"
        }

        if session_id:
            file_map = load_session_file_map(session_id)
            file_map["files"].append(file_info)
            save_session_file_map(session_id, file_map)

        return {
            "success": True,
            "file_id": file_id,
            "path": file_path,
            "original_name": file.filename,
            "session_id": session_id
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


@router.get("/session/{session_id}")
async def get_session_files(session_id: str):
    file_map = load_session_file_map(session_id)
    files = file_map.get("files", [])

    for f in files:
        if os.path.exists(f["stored_path"]):
            f["exists"] = True
            f["size"] = os.path.getsize(f["stored_path"])
        else:
            f["exists"] = False

    return {"session_id": session_id, "files": files, "total": len(files)}


@router.delete("/session/{session_id}/{file_id}")
async def delete_session_file(session_id: str, file_id: str):
    file_map = load_session_file_map(session_id)
    files = file_map.get("files", [])

    for i, f in enumerate(files):
        if f["file_id"] == file_id:
            stored_path = f["stored_path"]
            if os.path.exists(stored_path):
                try:
                    os.remove(stored_path)
                except Exception as e:
                    return {"success": False, "error": f"删除文件失败: {str(e)}"}

            files.pop(i)
            file_map["files"] = files
            save_session_file_map(session_id, file_map)
            return {"success": True, "message": f"文件 {f['original_name']} 已删除"}

    return {"success": False, "error": "文件不存在"}


@router.delete("/cleanup")
async def cleanup_old_files(days: int = 7, dry_run: bool = False):
    cutoff_time = datetime.now() - timedelta(days=days)
    deleted_files = []
    errors = []

    try:
        for filename in os.listdir(UPLOAD_DIR):
            file_path = os.path.join(UPLOAD_DIR, filename)
            if os.path.isfile(file_path):
                file_mtime = datetime.fromtimestamp(os.path.getmtime(file_path))
                if file_mtime < cutoff_time:
                    if dry_run:
                        deleted_files.append({
                            "filename": filename,
                            "size": os.path.getsize(file_path),
                            "modified": file_mtime.isoformat()
                        })
                    else:
                        try:
                            os.remove(file_path)
                            deleted_files.append({
                                "filename": filename,
                                "size": os.path.getsize(file_path) if os.path.exists(file_path) else 0,
                                "modified": file_mtime.isoformat()
                            })
                        except Exception as e:
                            errors.append({"filename": filename, "error": str(e)})

        for filename in os.listdir(SESSION_FILES_DIR):
            if filename.endswith("_files.json"):
                file_path = os.path.join(SESSION_FILES_DIR, filename)
                file_mtime = datetime.fromtimestamp(os.path.getmtime(file_path))
                if file_mtime < cutoff_time:
                    if dry_run:
                        deleted_files.append({
                            "filename": filename,
                            "modified": file_mtime.isoformat(),
                            "type": "map_file"
                        })
                    else:
                        try:
                            os.remove(file_path)
                            deleted_files.append({
                                "filename": filename,
                                "modified": file_mtime.isoformat(),
                                "type": "map_file"
                            })
                        except Exception as e:
                            errors.append({"filename": filename, "error": str(e)})

    except Exception as e:
        return {"success": False, "error": str(e)}

    return {
        "success": True,
        "deleted_count": len(deleted_files),
        "deleted_files": deleted_files,
        "errors": errors,
        "days": days,
        "dry_run": dry_run
    }


@router.get("/stats")
async def get_storage_stats():
    try:
        upload_files = []
        total_size = 0
        for filename in os.listdir(UPLOAD_DIR):
            file_path = os.path.join(UPLOAD_DIR, filename)
            if os.path.isfile(file_path):
                size = os.path.getsize(file_path)
                total_size += size
                upload_files.append({
                    "filename": filename,
                    "size": size,
                    "modified": datetime.fromtimestamp(os.path.getmtime(file_path)).isoformat()
                })

        session_map_count = len([f for f in os.listdir(SESSION_FILES_DIR) if f.endswith("_files.json")])

        return {
            "upload_dir": UPLOAD_DIR,
            "total_files": len(upload_files),
            "total_size_bytes": total_size,
            "total_size_mb": round(total_size / (1024 * 1024), 2),
            "session_maps": session_map_count,
            "files": upload_files
        }
    except Exception as e:
        return {"success": False, "error": str(e)}