"""Configurações compartilhadas de modelo e caminhos para os sub-agentes."""

import os
from pathlib import Path

from dotenv import load_dotenv
from google.adk.models import Gemini
from google.genai import types

load_dotenv()

MODEL = os.getenv("MODEL_NAME", "gemini-3.5-flash-lite")
MCP_SERVER_PATH = (Path(__file__).resolve().parent.parent / "mcp_server.py").resolve()


def make_model() -> Gemini:
    """Instancia o modelo Gemini com política padrão de retries."""
    return Gemini(
        model=MODEL,
        retry_options=types.HttpRetryOptions(
            attempts=5,
            initial_delay=5.0,
            max_delay=20.0,
        ),
    )


def default_generate_config(
    thinking_level: str | None = None,
) -> types.GenerateContentConfig:
    """Retorna a configuração padrão de geração HTTP e thinking_level."""
    if thinking_level is not None:
        return types.GenerateContentConfig(
            http_options=types.HttpOptions(timeout=90_000),
            thinking_config=types.ThinkingConfig(thinking_level=thinking_level),
        )
    return types.GenerateContentConfig(
        http_options=types.HttpOptions(timeout=90_000),
    )
