import os
import re
from typing import Literal
from urllib.parse import quote

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

load_dotenv()

FAL_KEY = os.getenv("FAL_KEY", "").strip()
FAL_MODEL = os.getenv("FAL_MODEL", "fal-ai/wan-25-preview/text-to-video").strip()
FAL_QUEUE = "https://queue.fal.run"
FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "*")

app = FastAPI(title="AI Cartoon Studio API", version="1.0.0")

origins = ["*"] if FRONTEND_ORIGIN == "*" else [x.strip() for x in FRONTEND_ORIGIN.split(",") if x.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

class GenerateRequest(BaseModel):
    prompt: str = Field(min_length=5, max_length=1400)
    aspect_ratio: Literal["16:9", "9:16", "1:1"] = "16:9"
    duration: Literal[5, 10] = 5
    resolution: Literal["480p", "720p", "1080p"] = "720p"

def auth_headers():
    if not FAL_KEY:
        raise HTTPException(
            status_code=503,
            detail="FAL_KEY সেট করা হয়নি। সার্ভারের .env ফাইলে fal API key দিন।"
        )
    return {"Authorization": f"Key {FAL_KEY}", "Content-Type": "application/json"}

@app.get("/api/health")
async def health():
    return {"ok": True, "provider_configured": bool(FAL_KEY), "model": FAL_MODEL}

@app.post("/api/generate")
async def generate(req: GenerateRequest):
    # Cartoon look is added as a default style cue; prompt remains user-controlled.
    prompt = (
        "Create a polished 2D animated cartoon video. "
        "Keep character design consistent, expressive faces, smooth motion, "
        "colorful family-friendly visuals. " + req.prompt
    )
    payload = {
        "prompt": prompt[:1500],
        "aspect_ratio": req.aspect_ratio,
        "duration": str(req.duration),
        "resolution": req.resolution,
        "enable_prompt_expansion": True,
        "enable_safety_checker": True,
    }
    url = f"{FAL_QUEUE}/{FAL_MODEL}"
    async with httpx.AsyncClient(timeout=45) as client:
        try:
            response = await client.post(url, headers=auth_headers(), json=payload)
            response.raise_for_status()
            data = response.json()
        except HTTPException:
            raise
        except httpx.HTTPStatusError as exc:
            try:
                detail = exc.response.json()
            except Exception:
                detail = exc.response.text[:1000]
            raise HTTPException(status_code=502, detail={"provider_error": detail})
        except httpx.RequestError as exc:
            raise HTTPException(status_code=502, detail=f"fal API-তে সংযোগ করা যায়নি: {exc}")

    request_id = data.get("request_id")
    if not request_id:
        raise HTTPException(status_code=502, detail={"message": "Provider request_id দেয়নি", "response": data})
    return {"request_id": request_id, "status": "IN_QUEUE", "model": FAL_MODEL}

@app.get("/api/status/{request_id}")
async def status(request_id: str):
    if not re.fullmatch(r"[A-Za-z0-9_-]{5,200}", request_id):
        raise HTTPException(status_code=400, detail="Invalid request ID")

    headers = auth_headers()
    encoded_model = quote(FAL_MODEL, safe="/")
    status_url = f"{FAL_QUEUE}/{encoded_model}/requests/{request_id}/status"
    result_url = f"{FAL_QUEUE}/{encoded_model}/requests/{request_id}"

    async with httpx.AsyncClient(timeout=30) as client:
        try:
            status_response = await client.get(status_url, headers=headers)
            status_response.raise_for_status()
            status_data = status_response.json()
            state = status_data.get("status", "IN_PROGRESS")

            if state == "COMPLETED":
                result_response = await client.get(result_url, headers=headers)
                result_response.raise_for_status()
                result_data = result_response.json()
                video = result_data.get("video") or {}
                video_url = video.get("url")
                if not video_url:
                    raise HTTPException(status_code=502, detail={"message": "ভিডিও URL পাওয়া যায়নি", "result": result_data})
                return {
                    "status": "COMPLETED",
                    "video_url": video_url,
                    "content_type": video.get("content_type", "video/mp4"),
                    "duration": video.get("duration"),
                    "width": video.get("width"),
                    "height": video.get("height"),
                }

            if state == "FAILED":
                return {"status": "FAILED", "error": status_data.get("error", "Generation failed")}
            return {"status": state, "logs": status_data.get("logs", [])}
        except HTTPException:
            raise
        except httpx.HTTPStatusError as exc:
            try:
                detail = exc.response.json()
            except Exception:
                detail = exc.response.text[:1000]
            raise HTTPException(status_code=502, detail={"provider_error": detail})
        except httpx.RequestError as exc:
            raise HTTPException(status_code=502, detail=f"Status check failed: {exc}")

# Serve the sample frontend from the same server.
app.mount("/", StaticFiles(directory="static", html=True), name="static")
