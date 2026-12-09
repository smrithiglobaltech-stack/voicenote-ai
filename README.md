<img width="1920" height="960" alt="Voicenote-ai1 png" src="https://github.com/user-attachments/assets/92934959-70b7-45ce-a1fc-d84138689ced" />
<img width="1920" height="1033" alt="Voicenote-ai2 png" src="https://github.com/user-attachments/assets/5ed9c12e-4bd5-46eb-873d-61e0d114146c" />
# VoiceNote AI

A multilingual speech-to-text web application built with **FastAPI**, **SQLAlchemy**, and **Google Gemini** for transcribing Hindi, English, and mixed Hindi–English (Hinglish) audio with persistent history management.

## App Preview

<img width="850" alt="VoiceNote AI Interface" src="https://github.com/user-attachments/assets/92934959-70b7-45ce-a1fc-d84138689ced" />

<img width="850" alt="VoiceNote AI Saved Transcriptions" src="https://github.com/user-attachments/assets/5ed9c12e-4bd5-46eb-873d-61e0d114146c" />

## Features

- **Voice Recording & Transcription (`/api/transcribe`):** Records audio from the browser via `MediaRecorder`, sends it to Gemini for transcription, and stores the result in the database.
- **CRUD History Dashboard (`/api/transcriptions`):** Create manual notes, search/filter saved transcriptions, edit existing items, copy text to clipboard, and delete records.
- **Retry & Fallback Handling:** Retries transient model overload errors (`503`) and falls back to a secondary configured model when needed.

## Tech Stack

- **Backend:** FastAPI, Uvicorn, SQLAlchemy, Pydantic, python-dotenv
- **AI:** Google GenAI SDK (`google-genai`)
- **Frontend:** HTML, CSS, JavaScript (`MediaRecorder` & browser live speech preview)

## Local Setup

1. Create and activate a virtual environment, then install dependencies:
   ```bash
   python -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt

## API Endpoints
- GET / : Serves the real-time transcription web interface
- GET /health : Returns server health status
- POST /transcribe : Processes audio input and returns Hindi-English transcription
