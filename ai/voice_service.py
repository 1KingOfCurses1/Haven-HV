"""
Voice Service
=============

Generates natural audio briefings using ElevenLabs.

This service converts text (refactor plans, risk assessments, summaries)
into natural-sounding audio using ElevenLabs' text-to-speech API.

Features:
- Text-to-speech conversion for briefings
- Audio caching for repeated playback
- Customizable voice selection
- Async audio generation

API KEY SETUP:
--------------
1. Go to https://elevenlabs.io/ and create a free account
2. Navigate to your Profile -> API Keys
3. Copy your API key
4. Add to your .env file:
   ELEVENLABS_API_KEY=your-api-key-here

Author: Aryan Verma, Shan Truong, Jerry Wu 
Last Edited: 2026-01-17
"""

import os
import hashlib
from pathlib import Path
from typing import Optional
import asyncio


class VoiceService:
    """
    Generates voice briefings using ElevenLabs API.
    Caches audio for repeated playback to reduce API calls.
    """
    
    def __init__(self):
        self._client = None
        self._cache_dir = Path("./audio_cache")
        self._cache_dir.mkdir(exist_ok=True)
        # Sarah - soft, soothing professional voice (replacement for Bella)
        self._voice_id = os.environ.get("ELEVENLABS_VOICE_ID", "EXAVITQu4vr4xnSDxMaL")
    
    def _get_client(self):
        """Lazy initialization of ElevenLabs client."""
        if self._client is None:
            try:
                from elevenlabs import ElevenLabs
                api_key = os.environ.get("ELEVENLABS_API_KEY")
                if not api_key:
                    raise ValueError(
                        "ELEVENLABS_API_KEY not set. "
                        "Get your free API key at https://elevenlabs.io/"
                    )
                self._client = ElevenLabs(api_key=api_key)
            except ImportError:
                raise ImportError(
                    "elevenlabs package not installed. "
                    "Run: pip install elevenlabs"
                )
        return self._client
    
    def _get_cache_path(self, text: str) -> Path:
        """Generate cache path from text hash."""
        text_hash = hashlib.md5(text.encode()).hexdigest()[:16]
        return self._cache_dir / f"briefing_{text_hash}.mp3"
    
    async def generate_briefing(
        self, 
        text: str,
        use_cache: bool = True
    ) -> bytes:
        """
        Generate audio briefing from text.
        
        Args:
            text: Text to convert to speech (max ~5000 chars for free tier)
            use_cache: Whether to use cached audio if available
        
        Returns:
            MP3 audio bytes
        """
        # Check cache first
        cache_path = self._get_cache_path(text)
        if use_cache and cache_path.exists():
            return cache_path.read_bytes()
        
        # Truncate text if too long (free tier limit)
        if len(text) > 5000:
            text = text[:4900] + "... End of briefing."
        
        # Generate new audio (run sync call in executor)
        def _generate():
            client = self._get_client()
            from elevenlabs import VoiceSettings
            audio = client.text_to_speech.convert(
                text=text,
                voice_id=self._voice_id,
                model_id="eleven_multilingual_v2",
                output_format="mp3_44100_128",
                voice_settings=VoiceSettings(
                    stability=0.8,        # Higher stability = more soothing and consistent
                    similarity_boost=0.75,
                    speed=1.1             # 1.1x speed as requested
                )
            )
            # Collect audio bytes from generator
            return b"".join(audio)
        
        loop = asyncio.get_event_loop()
        audio_bytes = await loop.run_in_executor(None, _generate)
        
        # Cache for future use
        try:
            cache_path.write_bytes(audio_bytes)
        except Exception as e:
            print(f"Warning: Failed to cache audio: {e}")
        
        return audio_bytes
    
    def summarize_refactor_for_voice(self, refactor_plan: dict) -> str:
        """
        Converts a refactor plan into a natural speech summary.
        
        Args:
            refactor_plan: The refactor plan dictionary
            
        Returns:
            Natural language summary ready for voice synthesis
        """
        summary = refactor_plan.get("summary", "No summary available")
        risk_score = refactor_plan.get("risk_score", 0)
        changes = refactor_plan.get("changes", [])
        
        # Build natural speech text
        text = f"""
        Here's your refactoring briefing.
        
        {summary}
        
        The overall risk score is {risk_score} out of 10.
        """
        
        if risk_score >= 7:
            text += """
            This is a high-risk change. I strongly recommend careful review,
            comprehensive testing, and possibly breaking this into smaller steps.
            """
        elif risk_score >= 4:
            text += """
            This is a moderate-risk change. Standard code review and testing
            should be sufficient, but pay attention to the affected areas.
            """
        else:
            text += """
            This is a low-risk change. It should be safe to proceed with
            standard review practices.
            """
        
        if changes:
            text += f"""
            The plan includes {len(changes)} file modifications.
            """
            
            # Summarize first few changes
            if len(changes) <= 3:
                for i, change in enumerate(changes, 1):
                    file_path = change.get("file_path", "Unknown file")
                    action = change.get("action", "modify")
                    text += f"Change {i}: {action} {file_path}. "
        
        return text.strip()
    
    def summarize_answer_for_voice(self, answer_text: str) -> str:
        """
        Prepare an answer for voice synthesis.
        Removes code blocks and technical formatting.
        
        Args:
            answer_text: The raw answer text
            
        Returns:
            Clean text suitable for voice
        """
        import re
        
        # Remove code blocks
        text = re.sub(r'```[\s\S]*?```', '[code block omitted]', answer_text)
        
        # Remove inline code
        text = re.sub(r'`[^`]+`', '', text)
        
        # Remove markdown links
        text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', text)
        
        # Remove excessive whitespace
        text = re.sub(r'\n{3,}', '\n\n', text)
        text = re.sub(r' {2,}', ' ', text)
        
        # Limit length
        if len(text) > 3000:
            text = text[:2900] + "... For the complete answer, please read the text response."
        
        return text.strip()
    
    async def is_available(self) -> bool:
        """Check if ElevenLabs is configured and available."""
        try:
            api_key = os.environ.get("ELEVENLABS_API_KEY")
            if not api_key:
                return False
            # Try to import the package
            from elevenlabs import ElevenLabs
            return True
        except ImportError:
            return False


# Singleton instance
voice_service = VoiceService()
