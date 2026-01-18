"""
Intent Router
=============

Rule-based intent classification that runs BEFORE the LLM.

This module intercepts user messages and classifies them into intent categories
to handle special cases (profile updates, greetings) without calling the LLM,
and to detect length constraints for post-processing.

INTENT TYPES:
-------------
- PROFILE_UPDATE: User is giving personal info ("my name is X")
- PROFILE_QUERY: User is asking about stored info ("what is my name")
- GREETING: Simple greetings ("hi", "hello")
- REPO_QA: Normal codebase questions (default)

USAGE:
------
    from reasoning.intent_router import classify_intent, Intent
    
    result = classify_intent("my name is Shan")
    if result.intent == Intent.PROFILE_UPDATE:
        # Handle profile update, skip LLM
        pass

Author: Shan Truong
Last Edited: 2026-01-18
"""

import re
from enum import Enum
from dataclasses import dataclass
from typing import Optional


class Intent(Enum):
    """Intent categories for user messages."""
    PROFILE_UPDATE = "profile_update"   # "my name is X", "call me X"
    PROFILE_QUERY = "profile_query"     # "what is my name", "do you remember me"
    GREETING = "greeting"               # "hi", "hello", "hey"
    REPO_QA = "repo_qa"                 # Normal codebase questions (default)


class ResponseDepth(Enum):
    """Response depth levels for adaptive verbosity."""
    BRIEF = "brief"           # 1-3 sentences, simple questions
    STANDARD = "standard"     # Moderate detail, default for most questions
    IN_DEPTH = "in_depth"     # Expanded explanations, user requested depth


@dataclass
class IntentResult:
    """Result of intent classification."""
    intent: Intent
    extracted_name: Optional[str] = None      # For PROFILE_UPDATE
    length_constraint: Optional[int] = None   # "in 3 sentences" → 3
    brevity_requested: bool = False           # "briefly", "short", "tldr"
    response_depth: ResponseDepth = ResponseDepth.STANDARD  # Adaptive verbosity level


# =============================================================================
# REGEX PATTERNS
# =============================================================================

# Profile update patterns (capture the name)
PROFILE_UPDATE_PATTERNS = [
    r"(?:my name is|i'm called|call me|i am|i'm)\s+([A-Za-z][A-Za-z\s]{0,30}?)(?:\.|,|!|\?|$)",
    r"(?:you can call me|just call me)\s+([A-Za-z][A-Za-z\s]{0,30}?)(?:\.|,|!|\?|$)",
]

# Profile query patterns
PROFILE_QUERY_PATTERNS = [
    r"what(?:'s| is) my name",
    r"do you (?:know|remember) (?:my name|me)",
    r"who am i",
    r"what do you call me",
]

# Greeting patterns
GREETING_PATTERNS = [
    r"^(?:hi|hello|hey|howdy|greetings|sup|yo)(?:\s|!|,|\.)*$",
    r"^(?:hi|hello|hey) there(?:\s|!|,|\.)*$",
    r"^good (?:morning|afternoon|evening)(?:\s|!|,|\.)*$",
]

# Length constraint patterns (capture the number)
LENGTH_CONSTRAINT_PATTERNS = [
    r"in\s+(\d+)(?:\s*-\s*\d+)?\s+(?:sentences?|lines?|words?)",  # "in 3-5 sentences"
    r"(?:give me|provide)\s+(\d+)\s+(?:sentences?|points?)",      # "give me 3 sentences"
    r"(?:max(?:imum)?|at most|no more than)\s+(\d+)\s+(?:sentences?|lines?)",
]

# Brevity keywords
BREVITY_KEYWORDS = [
    "briefly", "brief", "short", "concise", "tldr", "tl;dr", 
    "quick", "summary", "summarize", "one sentence", "one-liner"
]

# IN-DEPTH keywords (explicit user request for thorough explanation)
IN_DEPTH_KEYWORDS = [
    "in depth", "in-depth", "indepth",
    "detailed", "detail",
    "thorough", "thoroughly",
    "deep dive", "deep-dive", "deepdive",
    "walk me through", "walk through",
    "explain fully", "full explanation",
    "comprehensive", "extensively",
    "go deep", "elaborate", "expand on"
]

# Complexity indicators (suggest STANDARD or IN_DEPTH)
COMPLEXITY_KEYWORDS = [
    "architecture", "system", "design pattern",
    "how does .* work", "how do .* interact",
    "relationship between", "connection between",
    "each file", "all files", "every file",
    "memory", "concurrency", "threading", "async",
    "networking", "protocol", "flow"
]

# Simple question indicators (suggest BRIEF)
SIMPLE_QUESTION_KEYWORDS = [
    "what language", "what is the name",
    "which file", "where is",
    "what does .* do$",  # Simple "what does X do" questions
    "how many", "is there", "are there"
]

# Exclude patterns - don't match profile update if these are present
EXCLUDE_FROM_PROFILE = [
    r"i am (?:trying|running|getting|having|seeing|looking)",
    r"i'm (?:trying|running|getting|having|seeing|looking)",
    r"i am (?:not sure|confused|stuck)",
    r"i'm (?:not sure|confused|stuck)",
]


# =============================================================================
# CLASSIFICATION FUNCTIONS
# =============================================================================

def classify_intent(message: str) -> IntentResult:
    """
    Classify user message into an intent category.
    
    Args:
        message: User's message text
        
    Returns:
        IntentResult with intent type, depth level, and any extracted data
    """
    text = message.strip()
    text_lower = text.lower()
    
    # Check for length constraints first (can apply to any intent)
    length_constraint = _extract_length_constraint(text_lower)
    brevity_requested = _check_brevity(text_lower)
    
    # Classify response depth (BRIEF / STANDARD / IN_DEPTH)
    response_depth = _classify_response_depth(text_lower, brevity_requested)
    
    # Check for greetings (simple messages only)
    if _is_greeting(text_lower):
        return IntentResult(
            intent=Intent.GREETING,
            length_constraint=length_constraint,
            brevity_requested=brevity_requested,
            response_depth=ResponseDepth.BRIEF  # Greetings always brief
        )
    
    # Check for profile queries
    if _is_profile_query(text_lower):
        return IntentResult(
            intent=Intent.PROFILE_QUERY,
            length_constraint=length_constraint,
            brevity_requested=brevity_requested,
            response_depth=ResponseDepth.BRIEF  # Profile queries always brief
        )
    
    # Check for profile updates
    extracted_name = _extract_profile_name(text, text_lower)
    if extracted_name:
        return IntentResult(
            intent=Intent.PROFILE_UPDATE,
            extracted_name=extracted_name,
            length_constraint=length_constraint,
            brevity_requested=brevity_requested,
            response_depth=ResponseDepth.BRIEF  # Profile updates always brief
        )
    
    # Default to repo Q&A with calculated depth
    return IntentResult(
        intent=Intent.REPO_QA,
        length_constraint=length_constraint,
        brevity_requested=brevity_requested,
        response_depth=response_depth
    )


def _is_greeting(text_lower: str) -> bool:
    """Check if message is a simple greeting."""
    for pattern in GREETING_PATTERNS:
        if re.match(pattern, text_lower, re.IGNORECASE):
            return True
    return False


def _is_profile_query(text_lower: str) -> bool:
    """Check if message is asking about stored profile info."""
    for pattern in PROFILE_QUERY_PATTERNS:
        if re.search(pattern, text_lower, re.IGNORECASE):
            return True
    return False


def _extract_profile_name(text: str, text_lower: str) -> Optional[str]:
    """
    Extract name from profile update message.
    
    Returns None if not a profile update or if excluded pattern matches.
    """
    # Check exclusions first
    for exclude_pattern in EXCLUDE_FROM_PROFILE:
        if re.search(exclude_pattern, text_lower, re.IGNORECASE):
            return None
    
    # Try each profile update pattern
    for pattern in PROFILE_UPDATE_PATTERNS:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            name = match.group(1).strip()
            # Clean up and title-case the name
            name = _clean_name(name)
            if name and len(name) >= 2:
                return name
    
    return None


def _clean_name(name: str) -> str:
    """Clean and format extracted name."""
    # Remove trailing punctuation and common filler words
    name = re.sub(r'[.,!?]+$', '', name)
    name = name.strip()
    
    # Remove common filler phrases that might be captured
    fillers = ["and", "but", "so", "please", "thanks"]
    words = name.split()
    cleaned_words = []
    for word in words:
        if word.lower() in fillers:
            break  # Stop at filler word
        cleaned_words.append(word)
    
    if not cleaned_words:
        return ""
    
    # Title case
    return " ".join(word.capitalize() for word in cleaned_words)


def _extract_length_constraint(text_lower: str) -> Optional[int]:
    """Extract sentence/word limit from message."""
    for pattern in LENGTH_CONSTRAINT_PATTERNS:
        match = re.search(pattern, text_lower)
        if match:
            try:
                return int(match.group(1))
            except (ValueError, IndexError):
                pass
    
    # Special case: "one sentence" without number
    if "one sentence" in text_lower or "1 sentence" in text_lower:
        return 1
    
    return None


def _check_brevity(text_lower: str) -> bool:
    """Check if user requested brief/short response."""
    return any(keyword in text_lower for keyword in BREVITY_KEYWORDS)


def _classify_response_depth(text_lower: str, brevity_requested: bool) -> ResponseDepth:
    """
    Classify the appropriate response depth level.
    
    Priority:
    1. Explicit depth keywords → IN_DEPTH
    2. Brevity keywords → BRIEF
    3. Complexity indicators → STANDARD or IN_DEPTH
    4. Simple question patterns → BRIEF
    5. Default → STANDARD
    
    Args:
        text_lower: Lowercased user message
        brevity_requested: Whether brevity keywords were detected
        
    Returns:
        ResponseDepth level
    """
    # Priority 1: Explicit IN_DEPTH request overrides everything
    for keyword in IN_DEPTH_KEYWORDS:
        if keyword in text_lower:
            return ResponseDepth.IN_DEPTH
    
    # Priority 2: Explicit brevity request
    if brevity_requested:
        return ResponseDepth.BRIEF
    
    # Priority 3: Check for complexity indicators
    complexity_score = 0
    for pattern in COMPLEXITY_KEYWORDS:
        if re.search(pattern, text_lower):
            complexity_score += 1
    
    if complexity_score >= 2:
        # Multiple complexity indicators → IN_DEPTH
        return ResponseDepth.IN_DEPTH
    elif complexity_score == 1:
        # Single complexity indicator → STANDARD
        return ResponseDepth.STANDARD
    
    # Priority 4: Check for simple question patterns
    for pattern in SIMPLE_QUESTION_KEYWORDS:
        if re.search(pattern, text_lower):
            return ResponseDepth.BRIEF
    
    # Default: STANDARD
    return ResponseDepth.STANDARD


# =============================================================================
# RESPONSE GENERATORS
# =============================================================================

def generate_profile_update_response(name: str) -> str:
    """Generate response for profile update."""
    return f"Got it — I'll call you {name}."


def generate_profile_query_response(name: Optional[str]) -> str:
    """Generate response for profile query."""
    if name:
        return f"Your name is {name}."
    return "I don't have your name yet — what should I call you?"


def generate_greeting_response(name: Optional[str] = None) -> str:
    """Generate response for greeting."""
    if name:
        return f"Hello, {name}! How can I help you with this codebase?"
    return "Hello! How can I help you with this codebase?"


# =============================================================================
# MEMORY SCOPE CLASSIFICATION
# =============================================================================

class MemoryIntent:
    """Memory scope classification for user statements."""
    USER_GLOBAL = "user_global"   # Personal facts (name, school, role)
    REPO_SHARED = "repo_shared"   # Repo-specific conventions
    NONE = "none"                 # Not a memory statement


# Patterns for USER_GLOBAL memory (personal facts)
USER_GLOBAL_PATTERNS = [
    # Name patterns (already handled by PROFILE_UPDATE)
    # School / education
    (r"i (?:go to|attend|study at|am a student at)\s+(.+?)(?:\.|,|!|$)", "school"),
    (r"i'm (?:at|studying at|a student at)\s+(.+?)(?:\.|,|!|$)", "school"),
    (r"my (?:school|university|college) is\s+(.+?)(?:\.|,|!|$)", "school"),
    # Role / profession
    (r"i (?:am|work as) (?:a|an)\s+([\w\s]+?)(?:\.|,|!|$)", "role"),
    (r"i'm (?:a|an)\s+([\w\s]+?)(?:\.|,|!|$)", "role"),
    # Experience level
    (r"i'm (?:a )?(beginner|intermediate|advanced|expert|senior|junior)", "experience_level"),
    (r"i have (\d+) years? (?:of )?experience", "experience_level"),
    # Preferences
    (r"i prefer\s+(.+?)(?:\.|,|!|$)", "preference"),
    (r"please (?:always |)(?:be|use|respond)\s+(.+?)(?:\.|,|!|$)", "tone_preference"),
]

# Patterns for REPO_SHARED memory (repo conventions)
REPO_SHARED_PATTERNS = [
    (r"(?:for this (?:repo|project|codebase)),?\s+(.+?)(?:\.|,|!|$)", "convention"),
    (r"(?:in this (?:repo|project|codebase)),?\s+(.+?)(?:\.|,|!|$)", "convention"),
    (r"always use\s+(.+?)(?:\.|,|!|$)", "coding_style"),
    (r"(?:we|the team) (?:use|follow)\s+(.+?)(?:\.|,|!|$)", "convention"),
]

# Exclusion patterns (don't match memory if these are present)
MEMORY_EXCLUSIONS = [
    r"i (?:am|was) (?:trying|looking|getting|having|seeing)",
    r"i'm (?:trying|looking|getting|having|seeing)",
    r"please help",
    r"can you",
    r"how (?:do|can|should) i",
]


def classify_memory_intent(message: str) -> tuple[str, Optional[str], Optional[str]]:
    """
    Classify if a message contains memory to store.
    
    Args:
        message: User message text
        
    Returns:
        Tuple of (memory_intent, key, value)
        - memory_intent: USER_GLOBAL, REPO_SHARED, or NONE
        - key: Memory key (e.g., "school", "role", None if NONE)
        - value: Extracted value (or None if NONE)
    """
    text = message.strip()
    text_lower = text.lower()
    
    # Check exclusions first
    for pattern in MEMORY_EXCLUSIONS:
        if re.search(pattern, text_lower, re.IGNORECASE):
            return (MemoryIntent.NONE, None, None)
    
    # Check USER_GLOBAL patterns
    for pattern, key in USER_GLOBAL_PATTERNS:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            value = match.group(1).strip()
            # Clean up common filler words
            value = re.sub(r'^(a |an |the )', '', value, flags=re.IGNORECASE)
            value = re.sub(r'[.,!?]+$', '', value)
            if value and len(value) >= 2:
                return (MemoryIntent.USER_GLOBAL, key, value.strip())
    
    # Check REPO_SHARED patterns
    for pattern, key in REPO_SHARED_PATTERNS:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            value = match.group(1).strip()
            value = re.sub(r'[.,!?]+$', '', value)
            if value and len(value) >= 2:
                return (MemoryIntent.REPO_SHARED, key, value.strip())
    
    return (MemoryIntent.NONE, None, None)


def generate_memory_confirmation(key: str, value: str) -> str:
    """Generate confirmation response for memory storage."""
    key_labels = {
        "school": "your school",
        "role": "your role",
        "experience_level": "your experience level",
        "preference": "your preference",
        "tone_preference": "your tone preference",
        "convention": "a project convention",
        "coding_style": "a coding style preference",
    }
    label = key_labels.get(key, key.replace("_", " "))
    return f"Got it — I'll remember {label} as \"{value}\"."

