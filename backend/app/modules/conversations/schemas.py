"""Messages sent over the chat WebSocket. The frontend mirrors these in src/api/chatSocket.ts."""

from typing import Literal

from pydantic import BaseModel, Field


class ChatQuestion(BaseModel):
    """Client to server: one question."""

    type: Literal["question"] = "question"
    text: str = Field(min_length=1, max_length=2000)


class ChatDelta(BaseModel):
    """Server to client: the next piece of the answer."""

    type: Literal["delta"] = "delta"
    text: str


class ChatDone(BaseModel):
    """Server to client: the answer is complete."""

    type: Literal["done"] = "done"
    sources: list[str]


class ChatError(BaseModel):
    """Server to client: the turn failed; the socket stays open."""

    type: Literal["error"] = "error"
    code: str
    message: str
