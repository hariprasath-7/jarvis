from __future__ import annotations

import re

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .base import Tool, ToolExecutionError, ToolPermission, ToolResult

_WORD_RE = re.compile(r"[^\W_]+(?:['’\-][^\W_]+)*", re.UNICODE)
_SENTENCE_SPLIT_RE = re.compile(r"[.!?]+")


class TextAnalyzerInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(
        min_length=1,
        max_length=50_000,
        description="Text to analyze for word, character, sentence, and paragraph statistics.",
    )

    @field_validator("text")
    @classmethod
    def validate_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Text must not be empty.")
        return value


class TextAnalyzerTool(Tool):
    name = "text_analyzer"
    description = (
        "Analyze text and return statistics such as word count, character count, sentence count, "
        "paragraph count, line count, and average word length."
    )
    input_model = TextAnalyzerInput
    permission = ToolPermission.READ_ONLY
    requires_approval = False
    timeout_seconds = 2.0

    async def execute(self, arguments: BaseModel) -> ToolResult:
        if not isinstance(arguments, TextAnalyzerInput):
            raise ToolExecutionError("Invalid text analyzer arguments.")
        text = arguments.text
        words = _WORD_RE.findall(text)
        word_count = len(words)
        sentence_parts = [part.strip() for part in _SENTENCE_SPLIT_RE.split(text) if part.strip()]
        sentence_count = len(sentence_parts)
        if sentence_count == 0 and text.strip():
            sentence_count = 1
        paragraphs = [part for part in re.split(r"\n\s*\n", text.strip()) if part.strip()]
        line_count = len(text.splitlines()) or (1 if text else 0)
        unique_words = {word.lower() for word in words}
        average_word_length = (
            round(sum(len(word) for word in words) / word_count, 2) if word_count else 0.0
        )
        data = {
            "word_count": word_count,
            "character_count": len(text),
            "character_count_no_whitespace": len(re.sub(r"\s", "", text)),
            "sentence_count": sentence_count,
            "paragraph_count": len(paragraphs),
            "line_count": line_count,
            "unique_word_count": len(unique_words),
            "average_word_length": average_word_length,
        }
        content = (
            f"{word_count} words, {len(text)} characters, {sentence_count} sentences, "
            f"{len(paragraphs)} paragraphs."
        )
        return ToolResult(ok=True, content=content, data=data)
