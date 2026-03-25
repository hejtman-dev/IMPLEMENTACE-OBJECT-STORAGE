from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

import aiofiles
from fastapi import FastAPI, File, Header, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel


BASE_DIR = Path(__file__).resolve().parent
STORAGE_DIR = BASE_DIR / "storage"
METADATA_FILE = BASE_DIR / "files_db.json"
DEFAULT_USER_ID = "anonymous"
CHUNK_SIZE = 1024 * 1024


app = FastAPI(
    title="Mini Object Storage",
    description="Simple object storage service inspired by S3.",
    version="1.0.0",
)


class FileMetadata(BaseModel):
    id: str
    user_id: str
    filename: str
    path: str
    size: int
    created_at: datetime


class FileUploadResponse(BaseModel):
    id: str
    filename: str
    size: int


def get_user_id(x_user_id: str | None) -> str:
    return x_user_id or DEFAULT_USER_ID


def ensure_storage_ready() -> None:
    STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    if not METADATA_FILE.exists():
        METADATA_FILE.write_text("[]", encoding="utf-8")


def load_metadata() -> list[dict[str, Any]]:
    ensure_storage_ready()
    try:
        return json.loads(METADATA_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise RuntimeError("Metadata file is corrupted.") from exc


def save_metadata(records: list[dict[str, Any]]) -> None:
    METADATA_FILE.write_text(
        json.dumps(records, indent=2, ensure_ascii=True),
        encoding="utf-8",
    )


def find_record(file_id: str) -> dict[str, Any] | None:
    records = load_metadata()
    return next((record for record in records if record["id"] == file_id), None)


def require_record_for_user(file_id: str, user_id: str) -> dict[str, Any]:
    record = find_record(file_id)
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found.")
    if record["user_id"] != user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
    return record


@app.on_event("startup")
async def startup() -> None:
    ensure_storage_ready()


@app.get("/")
async def root() -> dict[str, str]:
    return {"message": "Mini object storage is running."}


@app.post(
    "/files/upload",
    response_model=FileUploadResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_file(
    file: UploadFile = File(...),
    x_user_id: str | None = Header(default=None),
) -> FileUploadResponse:
    ensure_storage_ready()
    user_id = get_user_id(x_user_id)
    file_id = str(uuid4())
    user_storage_dir = STORAGE_DIR / user_id
    user_storage_dir.mkdir(parents=True, exist_ok=True)
    file_path = user_storage_dir / file_id

    size = 0
    async with aiofiles.open(file_path, "wb") as out_file:
        while chunk := await file.read(CHUNK_SIZE):
            size += len(chunk)
            await out_file.write(chunk)

    record = FileMetadata(
        id=file_id,
        user_id=user_id,
        filename=file.filename or "uploaded-file",
        path=str(file_path.relative_to(BASE_DIR)),
        size=size,
        created_at=datetime.now(timezone.utc),
    )

    records = load_metadata()
    records.append(record.model_dump(mode="json"))
    save_metadata(records)

    await file.close()
    return FileUploadResponse(id=record.id, filename=record.filename, size=record.size)


@app.get("/files", response_model=list[FileMetadata])
async def list_files(x_user_id: str | None = Header(default=None)) -> list[FileMetadata]:
    user_id = get_user_id(x_user_id)
    records = load_metadata()
    return [FileMetadata(**record) for record in records if record["user_id"] == user_id]


@app.get("/files/{file_id}")
async def download_file(
    file_id: str,
    x_user_id: str | None = Header(default=None),
) -> FileResponse:
    user_id = get_user_id(x_user_id)
    record = require_record_for_user(file_id, user_id)
    file_path = BASE_DIR / record["path"]
    if not file_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stored file not found.")

    return FileResponse(
        path=file_path,
        media_type="application/octet-stream",
        filename=record["filename"],
    )


@app.delete("/files/{file_id}")
async def delete_file(
    file_id: str,
    x_user_id: str | None = Header(default=None),
) -> dict[str, str]:
    user_id = get_user_id(x_user_id)
    record = require_record_for_user(file_id, user_id)
    file_path = BASE_DIR / record["path"]
    if file_path.exists():
        file_path.unlink()

    records = load_metadata()
    updated_records = [item for item in records if item["id"] != file_id]
    save_metadata(updated_records)

    return {"message": f"File {file_id} deleted successfully."}
