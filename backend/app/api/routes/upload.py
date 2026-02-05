"""File upload routes."""

import os
import uuid
from typing import Annotated

import aiofiles
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.api.deps import CurrentUser, DBSession
from app.core.config import settings
from app.core.logging import get_logger

# Rate limiter for upload routes
limiter = Limiter(key_func=get_remote_address)
from app.models.transcription import Transcription, TranscriptionLanguage, TranscriptionStatus
from app.schemas.transcription import TranscriptionUploadResponse
from app.workers.tasks import process_transcription

logger = get_logger(__name__)

router = APIRouter(prefix="/upload", tags=["Upload"])


def get_file_extension(filename: str) -> str:
    """Get file extension from filename."""
    return filename.rsplit(".", 1)[-1].lower() if "." in filename else ""


def validate_file(file: UploadFile) -> None:
    """Validate uploaded file."""
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Filename is required",
        )

    extension = get_file_extension(file.filename)
    if extension not in settings.ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File type not allowed. Allowed: {', '.join(settings.ALLOWED_EXTENSIONS)}",
        )


@router.post("/", response_model=TranscriptionUploadResponse)
@limiter.limit("10/minute")
async def upload_file(
    request: Request,
    file: Annotated[UploadFile, File(...)],
    db: DBSession,
    current_user: CurrentUser,
    language: Annotated[str, Form()] = "pt-BR",
):
    """Upload an audio/video file for transcription.

    The file will be saved and queued for processing.
    Use the returned ID to check transcription status.
    """
    # Validate file
    validate_file(file)

    # Parse language
    try:
        lang = TranscriptionLanguage(language.replace("-", "_").upper())
    except ValueError:
        lang = TranscriptionLanguage.PT_BR

    # Generate unique filename
    file_id = str(uuid.uuid4())
    extension = get_file_extension(file.filename)
    unique_filename = f"{file_id}.{extension}"
    file_path = os.path.join(settings.UPLOAD_DIR, unique_filename)

    # Ensure upload directory exists
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)

    try:
        # Save file
        async with aiofiles.open(file_path, "wb") as out_file:
            content = await file.read()

            # Check file size
            file_size = len(content)
            max_size = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
            if file_size > max_size:
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail=f"File too large. Maximum size: {settings.MAX_UPLOAD_SIZE_MB}MB",
                )

            await out_file.write(content)

        # Create transcription record
        transcription = Transcription(
            user_id=current_user.id,
            filename=unique_filename,
            original_filename=file.filename,
            file_path=file_path,
            file_size_bytes=file_size,
            mime_type=file.content_type,
            language=lang,
            status=TranscriptionStatus.PENDING,
        )

        db.add(transcription)
        await db.commit()
        await db.refresh(transcription)

        logger.info(
            "file_uploaded",
            transcription_id=str(transcription.id),
            filename=file.filename,
            size_bytes=file_size,
            user_id=str(current_user.id),
        )

        # Queue for processing
        process_transcription.delay(str(transcription.id))

        return TranscriptionUploadResponse(
            id=transcription.id,
            filename=file.filename,
            status=transcription.status,
            message="File uploaded successfully. Processing will begin shortly.",
        )

    except HTTPException:
        # Clean up file on HTTP error
        if os.path.exists(file_path):
            os.remove(file_path)
        raise
    except Exception as e:
        # Clean up file on error
        if os.path.exists(file_path):
            os.remove(file_path)

        logger.error("upload_failed", error=str(e), filename=file.filename)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to upload file",
        ) from e


@router.post("/url")
@limiter.limit("10/minute")
async def upload_from_url(
    request: Request,
    url: str,
    db: DBSession,
    current_user: CurrentUser,
    language: str = "pt-BR",
):
    """Upload a file from URL for transcription.

    Downloads the file from the provided URL and queues for processing.
    """
    import httpx

    # Parse language
    try:
        lang = TranscriptionLanguage(language.replace("-", "_").upper())
    except ValueError:
        lang = TranscriptionLanguage.PT_BR

    # Generate unique filename
    file_id = str(uuid.uuid4())

    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(url, follow_redirects=True)
            response.raise_for_status()

            # Get content type and extension
            content_type = response.headers.get("content-type", "")
            extension = "mp3"  # default

            if "mp4" in content_type or "video" in content_type:
                extension = "mp4"
            elif "wav" in content_type:
                extension = "wav"
            elif "webm" in content_type:
                extension = "webm"

            unique_filename = f"{file_id}.{extension}"
            file_path = os.path.join(settings.UPLOAD_DIR, unique_filename)

            # Ensure upload directory exists
            os.makedirs(settings.UPLOAD_DIR, exist_ok=True)

            # Save file
            content = response.content
            file_size = len(content)

            max_size = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
            if file_size > max_size:
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail=f"File too large. Maximum size: {settings.MAX_UPLOAD_SIZE_MB}MB",
                )

            async with aiofiles.open(file_path, "wb") as out_file:
                await out_file.write(content)

        # Create transcription record
        original_filename = url.split("/")[-1] or f"download.{extension}"

        transcription = Transcription(
            user_id=current_user.id,
            filename=unique_filename,
            original_filename=original_filename,
            file_path=file_path,
            file_size_bytes=file_size,
            mime_type=content_type,
            language=lang,
            status=TranscriptionStatus.PENDING,
        )

        db.add(transcription)
        await db.commit()
        await db.refresh(transcription)

        # Queue for processing
        process_transcription.delay(str(transcription.id))

        return TranscriptionUploadResponse(
            id=transcription.id,
            filename=original_filename,
            status=transcription.status,
            message="File downloaded and queued for processing.",
        )

    except httpx.HTTPError as e:
        logger.error("url_download_failed", error=str(e), url=url)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to download file from URL: {str(e)}",
        ) from e


@router.get("/supported-formats")
async def get_supported_formats():
    """Get list of supported file formats."""
    return {
        "formats": settings.ALLOWED_EXTENSIONS,
        "max_size_mb": settings.MAX_UPLOAD_SIZE_MB,
    }
