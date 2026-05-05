"""
LLM Service — centralized wrapper around the Anthropic Claude API.
All prompts flow through here for easy swapping/logging/rate-limiting.
"""

import os
import logging
from typing import Optional

import anthropic

logger = logging.getLogger(__name__)

# Initialize client once at module load (reads ANTHROPIC_API_KEY from env)
_client: Optional[anthropic.Anthropic] = None


def get_client() -> anthropic.Anthropic:
    """Lazy singleton: initialize Anthropic client only when first needed"""
    global _client
    if _client is None:
        api_key = os.getenv("ANTHROPIC_API_KEY")
        if not api_key:
            raise EnvironmentError(
                "ANTHROPIC_API_KEY environment variable not set. "
                "Create a .env file with ANTHROPIC_API_KEY=your_key_here"
            )
        _client = anthropic.Anthropic(api_key=api_key)
    return _client


def call_llm(
    user_message: str,
    system: str = "You are a helpful AI assistant.",
    max_tokens: int = 1000,
    model: str = "claude-opus-4-5",
) -> str:
    """
    Core LLM call. Returns the assistant's text response.
    
    Args:
        user_message: The user/human turn content
        system: System prompt to set behavior
        max_tokens: Maximum tokens in response
        model: Claude model to use
    
    Returns:
        Text response string from the model
    
    Raises:
        anthropic.APIError: On API failures (handled by callers)
    """
    client = get_client()
    
    logger.debug(f"LLM call | model={model} | max_tokens={max_tokens}")
    
    response = client.messages.create(
        model=model,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": user_message}],
    )
    
    # Extract text from first content block
    return response.content[0].text


def call_llm_with_history(
    messages: list[dict],
    system: str = "You are a helpful AI assistant.",
    max_tokens: int = 1000,
    model: str = "claude-opus-4-5",
) -> str:
    """
    Multi-turn conversation call — passes full message history.
    messages format: [{"role": "user"|"assistant", "content": "text"}, ...]
    """
    client = get_client()
    
    response = client.messages.create(
        model=model,
        max_tokens=max_tokens,
        system=system,
        messages=messages,
    )
    
    return response.content[0].text
