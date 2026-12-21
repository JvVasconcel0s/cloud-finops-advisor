"""Nó de emissão final do ADR formatado em Markdown no chat."""

from google.adk.events.event import Event
from google.adk.workflow import node
from google.genai import types

from app.schemas import AdrFinal, garantir_disclaimer_adr


@node(name="exibir_adr_markdown")
def exibir_adr_markdown(node_input: AdrFinal):
    """Emite o ADR final em Markdown garantindo o disclaimer direcional."""
    markdown_final = garantir_disclaimer_adr(node_input.adr_markdown)
    yield Event(
        content=types.Content(
            role="model",
            parts=[types.Part.from_text(text=markdown_final)],
        )
    )
    yield Event(output=markdown_final)
