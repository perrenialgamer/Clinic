"""Patient file uploads (radiographs, photos, scans) with validation."""

from __future__ import annotations

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Response,
    UploadFile,
    status,
)
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import record
from app.core.config import settings
from app.core.database import get_db
from app.core.deps import require_staff
from app.models.enums import FileType
from app.models.file import PatientFile
from app.models.patient import Patient
from app.models.user import User
from app.schemas.clinical import FileOut
from app.services.storage import build_key, get_storage

router = APIRouter(prefix="/api/files", tags=["files"])

# Allow-list of accepted content types (defence against arbitrary uploads).
_ALLOWED_TYPES = {
    "image/jpeg", "image/png", "image/gif", "image/webp", "image/bmp",
    "image/tiff", "application/pdf", "application/dicom", "application/octet-stream",
}


@router.get("", response_model=list[FileOut])
def list_files(
    patient_id: int, db: Session = Depends(get_db), _: User = Depends(require_staff)
):
    return list(
        db.scalars(
            select(PatientFile)
            .where(PatientFile.patient_id == patient_id)
            .order_by(PatientFile.created_at.desc())
        )
    )


@router.post("", response_model=FileOut, status_code=status.HTTP_201_CREATED)
async def upload_file(
    patient_id: int = Form(...),
    file_type: FileType = Form(FileType.document),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    staff: User = Depends(require_staff),
):
    if not db.get(Patient, patient_id):
        raise HTTPException(status_code=404, detail="Patient not found.")
    if file.content_type and file.content_type not in _ALLOWED_TYPES:
        raise HTTPException(status_code=415, detail=f"Unsupported type: {file.content_type}")

    data = await file.read()
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=413, detail=f"File exceeds {settings.max_upload_mb} MB limit."
        )

    key = build_key(patient_id, file.filename or "upload")
    get_storage().save(key, data, file.content_type)

    record_row = PatientFile(
        patient_id=patient_id,
        uploaded_by_id=staff.id,
        file_type=file_type,
        original_name=file.filename or "upload",
        storage_key=key,
        content_type=file.content_type,
        size_bytes=len(data),
    )
    db.add(record_row)
    db.commit()
    db.refresh(record_row)
    record(db, user_id=staff.id, action="file_upload", entity="file", entity_id=record_row.id)
    return record_row


@router.get("/{file_id}/download")
def download_file(
    file_id: int, db: Session = Depends(get_db), _: User = Depends(require_staff)
):
    row = db.get(PatientFile, file_id)
    if not row:
        raise HTTPException(status_code=404, detail="File not found.")
    data = get_storage().load(row.storage_key)
    return Response(
        content=data,
        media_type=row.content_type or "application/octet-stream",
        headers={"Content-Disposition": f'inline; filename="{row.original_name}"'},
    )


@router.delete("/{file_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_file(
    file_id: int, db: Session = Depends(get_db), staff: User = Depends(require_staff)
):
    row = db.get(PatientFile, file_id)
    if not row:
        raise HTTPException(status_code=404, detail="File not found.")
    get_storage().delete(row.storage_key)
    db.delete(row)
    db.commit()
    record(db, user_id=staff.id, action="file_delete", entity="file", entity_id=file_id)
