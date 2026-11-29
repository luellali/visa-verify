"""Local-only FunASR transcription service; does not persist submitted audio."""

import asyncio
import hmac
import io
import os
import wave
from contextlib import asynccontextmanager

import numpy as np
from fastapi import FastAPI, Header, HTTPException, UploadFile
from funasr import AutoModel

model = None
inference_lock = asyncio.Lock()


@asynccontextmanager
async def lifespan(app: FastAPI):
    global model
    model = AutoModel(
        model="iic/speech_paraformer-large_asr_nat-zh-cn-16k-common-vocab8404-pytorch",
        model_revision="v2.0.4", hub="ms", device="cpu", disable_update=True,
    )
    yield
    model = None


app = FastAPI(lifespan=lifespan)


@app.get("/health")
def health():
    return {"ready": model is not None}


@app.post("/transcribe")
async def transcribe(audio: UploadFile, x_api_key: str = Header(default="")):
    secret = os.environ.get("ASR_API_KEY", "")
    if not secret or not hmac.compare_digest(secret, x_api_key):
        raise HTTPException(status_code=401, detail="Unauthorized")
    raw = await audio.read(3_000_001)
    if not raw or len(raw) > 3_000_000:
        raise HTTPException(status_code=413, detail="Audio too large")
    try:
        with wave.open(io.BytesIO(raw), "rb") as wav:
            if (wav.getnchannels(), wav.getsampwidth(), wav.getframerate(), wav.getcomptype()) != (1, 2, 16000, "NONE"):
                raise ValueError("Invalid audio format")
            frames = wav.getnframes()
            if not 0 < frames <= 90 * 16000:
                raise ValueError("Invalid audio length")
            pcm = wav.readframes(frames)
            if len(pcm) != frames * 2:
                raise ValueError("Truncated audio")
        samples = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768.0
        async with inference_lock:
            result = await asyncio.to_thread(model.generate, input=samples, fs=16000)
        text = result[0].get("text", "")
        if not isinstance(text, str):
            raise ValueError("Invalid result")
        return {"text": text[:10000]}
    except (wave.Error, EOFError, ValueError, IndexError, TypeError):
        raise HTTPException(status_code=422, detail="Invalid audio or speech result")
