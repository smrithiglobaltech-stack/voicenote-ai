import os
import time
import base64
from datetime import datetime

from dotenv import load_dotenv
from fastapi import (
    FastAPI,
    Depends,
    HTTPException,
    UploadFile,
    File
)
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from google import genai

from database import SessionLocal, engine, Base
from models import Transcription


# ==========================================
# 1. LOAD ENVIRONMENT VARIABLES
# ==========================================

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-4-hydrogen")
GEMINI_FALLBACK_MODEL = os.getenv("GEMINI_FALLBACK_MODEL", "gemini-2.5-flash")

client = (
    genai.Client(api_key=GEMINI_API_KEY)
    if GEMINI_API_KEY
    else None
)


# ==========================================
# 2. CREATE DATABASE TABLES
# ==========================================

Base.metadata.create_all(bind=engine)


# ==========================================
# 3. CREATE FASTAPI APPLICATION
# ==========================================

app = FastAPI(
    title="VoiceNote AI",
    description="AI-powered Hindi-English Speech Transcription Application",
    version="2.0"
)


# ==========================================
# 4. DATABASE CONNECTION
# ==========================================

def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()


# ==========================================
# 5. REQUEST AND RESPONSE MODELS
# ==========================================

class TextIn(BaseModel):
    text: str = Field(min_length=1)


class TranscriptionOut(BaseModel):
    id: int
    text: str
    created_at: datetime

    model_config = {"from_attributes": True}


# ==========================================
# 6. GET - VIEW ALL TRANSCRIPTIONS
# ==========================================

@app.get(
    "/api/transcriptions",
    response_model=list[TranscriptionOut]
)
def get_transcriptions(db: Session = Depends(get_db)):

    return (
        db.query(Transcription)
        .order_by(Transcription.id.desc())
        .all()
    )


# ==========================================
# 7. POST - ADD TRANSCRIPTION MANUALLY
# ==========================================

@app.post(
    "/api/transcriptions",
    response_model=TranscriptionOut
)
def create_transcription(
    body: TextIn,
    db: Session = Depends(get_db)
):

    item = Transcription(text=body.text)

    db.add(item)
    db.commit()
    db.refresh(item)

    return item


# ==========================================
# 8. PUT - UPDATE TRANSCRIPTION
# ==========================================

@app.put(
    "/api/transcriptions/{item_id}",
    response_model=TranscriptionOut
)
def update_transcription(
    item_id: int,
    body: TextIn,
    db: Session = Depends(get_db)
):

    item = db.get(Transcription, item_id)

    if not item:
        raise HTTPException(
            status_code=404,
            detail="Transcription not found"
        )

    item.text = body.text

    db.commit()
    db.refresh(item)

    return item


# ==========================================
# 9. DELETE - REMOVE TRANSCRIPTION
# ==========================================

@app.delete("/api/transcriptions/{item_id}")
def delete_transcription(
    item_id: int,
    db: Session = Depends(get_db)
):

    item = db.get(Transcription, item_id)

    if not item:
        raise HTTPException(
            status_code=404,
            detail="Transcription not found"
        )

    db.delete(item)
    db.commit()

    return {
        "message": "Transcription deleted successfully"
    }


# ==========================================
# 10. VOICE TO TEXT USING GEMINI AI
# ==========================================

@app.post("/api/transcribe")
async def transcribe_audio(
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):

    if client is None:
        raise HTTPException(
            status_code=503,
            detail="Gemini API key is not configured."
        )

    try:

        # Read uploaded audio
        audio_data = await file.read()

        if not audio_data:
            raise HTTPException(
                status_code=400,
                detail="The uploaded audio file is empty."
            )

        # Keep the request under the inline audio limit
        if len(audio_data) > 18 * 1024 * 1024:
            raise HTTPException(
                status_code=413,
                detail="Audio file is too large. Please record a shorter clip."
            )

        # Get audio format
        mime_type = (
            file.content_type or "audio/webm"
        ).split(";")[0].lower()

        supported_formats = {
            "audio/wav",
            "audio/mp3",
            "audio/aiff",
            "audio/aac",
            "audio/ogg",
            "audio/flac",
            "audio/mpeg",
            "audio/m4a",
            "audio/l16",
            "audio/opus",
            "audio/alaw",
            "audio/mulaw",
            "audio/webm"
        }

        if mime_type not in supported_formats:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported audio format: {mime_type}"
            )

        # Convert audio into Base64
        encoded_audio = base64.b64encode(
            audio_data
        ).decode("utf-8")

        # Prompt Gemini to transcribe speech
        prompt = """
        Generate an accurate verbatim transcription
        of the uploaded audio.

        The speaker may mix Hindi and English
        in the same sentence.

        Example:
        "Kal meeting hai at 5 pm."

        Instructions:
1. Preserve the original spoken words.
2. Recognize Hindi and English mixed speech.
3. Do not summarize or translate.
4. Do not add imaginary words.
5. Return only the transcription.
        """

        # Send audio to Gemini with retry and fallback model on overload
        models_to_try = []
        for m in (GEMINI_MODEL, GEMINI_FALLBACK_MODEL):
            if m and m not in models_to_try:
                models_to_try.append(m)

        response = None
        last_error = None

        for model_name in models_to_try:
            for attempt in range(2):
                try:
                    response = client.interactions.create(
                        model=model_name,
                        input=[
                            {
                                "type": "text",
                                "text": prompt
                            },
                            {
                                "type": "audio",
                                "data": encoded_audio,
                                "mime_type": mime_type
                            }
                        ]
                    )
                    break
                except Exception as api_err:
                    last_error = api_err
                    err_str = str(api_err).lower()
                    is_overload = (
                        "503" in err_str
                        or "service_unavailable" in err_str
                        or "high demand" in err_str
                        or "unavailable" in err_str
                    )
                    if is_overload and attempt == 0:
                        time.sleep(1.5)
                        continue
                    break
            if response is not None:
                break

        if response is None:
            raise last_error or RuntimeError("Gemini transcription request failed.")

        # Extract generated text
        transcript = (
            response.output_text or ""
        ).strip()

        if not transcript:
            raise HTTPException(
                status_code=502,
                detail="Gemini did not return a transcription."
            )

        # Save generated transcript in database
        item = Transcription(text=transcript)

        db.add(item)
        db.commit()
        db.refresh(item)

        # Return transcription to frontend
        return {
            "message": "Voice transcription successful!",
            "id": item.id,
            "text": item.text,
            "created_at": item.created_at
        }

    except HTTPException:
        raise

    except Exception as e:

        db.rollback()

        print("TRANSCRIPTION ERROR:", str(e))

        raise HTTPException(
            status_code=502,
            detail="Audio transcription failed. Check the server terminal for details."
        )

    finally:
        await file.close()


# ==========================================
# 11. CONNECT FRONTEND
# ==========================================

app.mount(
    "/static",
    StaticFiles(directory="static"),
    name="static"
)


# ==========================================
# 12. HOMEPAGE
# ==========================================

@app.get("/")
def home():

    return FileResponse("static/index.html")

@app.get('/health')
def health_check():
    return {'status': 'healthy'}
