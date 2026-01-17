"""
Voice Briefing Routes
=====================

API endpoints for generating audio briefings using ElevenLabs.

Provides text-to-speech conversion for refactor plans, answers,
and custom text to create an immersive "Staff Engineer" experience.

ENDPOINTS:
    POST /voice/briefing     - Generate audio from text
    POST /voice/status       - Check if ElevenLabs is configured

Author: Aryan Verma, Jerry Wu, Shan Truong
Last Edited: 2026-01-17
"""

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field


router = APIRouter(tags=["voice"])


class BriefingRequest(BaseModel):
    """Request to generate audio briefing."""
    text: str = Field(..., description="Text to convert to speech", min_length=10, max_length=5000)


class VoiceStatusResponse(BaseModel):
    """Voice service status response."""
    available: bool
    message: str


@router.post("/voice/briefing")
async def generate_voice_briefing(request: BriefingRequest):
    """
    Generate audio briefing from text using ElevenLabs.
    
    Returns MP3 audio that can be played directly in the browser.
    
    Note: Requires ELEVENLABS_API_KEY to be set in environment.
    Get your free API key at https://elevenlabs.io/
    """
    from ai.voice_service import voice_service
    
    try:
        audio_bytes = await voice_service.generate_briefing(request.text)
        return Response(
            content=audio_bytes,
            media_type="audio/mpeg",
            headers={
                "Content-Disposition": "inline; filename=briefing.mp3",
                "Cache-Control": "public, max-age=3600"  # Cache for 1 hour
            }
        )
    except ValueError as e:
        raise HTTPException(
            status_code=400, 
            detail=str(e)
        )
    except ImportError as e:
        raise HTTPException(
            status_code=501, 
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=500, 
            detail=f"Failed to generate audio: {str(e)}"
        )


@router.get("/voice/status")
async def get_voice_status() -> VoiceStatusResponse:
    """
    Check if ElevenLabs voice service is available.
    
    Returns whether the API key is configured and the package is installed.
    """
    from ai.voice_service import voice_service
    
    available = await voice_service.is_available()
    
    if available:
        return VoiceStatusResponse(
            available=True,
            message="ElevenLabs voice service is configured and ready."
        )
    else:
        return VoiceStatusResponse(
            available=False,
            message="ElevenLabs not configured. Set ELEVENLABS_API_KEY in your environment."
        )


@router.post("/repos/{repo_id}/refactor/{plan_id}/briefing")
async def generate_refactor_briefing(repo_id: str, plan_id: str):
    """
    Generate audio briefing for a specific refactor plan.
    
    This endpoint fetches the refactor plan, converts it to natural
    language, and generates audio using ElevenLabs.
    """
    # TODO: Implement once refactor plans are stored with IDs
    raise HTTPException(
        status_code=501, 
        detail="Refactor plan briefing not yet implemented. Use /voice/briefing with custom text."
    )