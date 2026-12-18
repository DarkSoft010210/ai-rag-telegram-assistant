"""Run with python -m uvicorn src.support_api:create_app --factory --no-access-log."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from src.support import SupportDesk

Language = Literal["ru", "en"]
BODY_LIMIT = 8192
INVALID = {"detail": "Send a question of 2 to 500 characters and an optional lang of ru or en."}
OVERSIZE = {"detail": f"Request body exceeds {BODY_LIMIT} bytes."}
QUESTIONS = {
    "return": {"lang": "en", "question": "How do I return a product?"},
    "damaged": {"lang": "ru", "question": "Мой заказ поврежден, что делать?"},
    "unknown": {"question": "Куда сходить в выходные?"},
    "twoTopics": {"lang": "en", "question": "Where is my receipt and how do I return my order?"},
    "tooShort": {"question": "?"},
}
REQUEST_EXAMPLES = {name: {"value": query} for name, query in QUESTIONS.items()}


class SupportRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    question: str = Field(min_length=2, max_length=500)
    lang: Language = "ru"


class Citation(BaseModel):
    id: str
    section: str
    title: str
    detail: str


class HandbookAnswer(BaseModel):
    route: Literal["answer"]
    lang: Language
    revision: str
    answer: str
    source: Citation
    similarity: float = Field(ge=0, le=1)


class OperatorReview(BaseModel):
    route: Literal["operator"]
    lang: Language
    revision: str
    reason: Literal["individual", "unknown", "multiple", "ambiguous"]


class Problem(BaseModel):
    detail: str


class BodyLimit:
    """Count streamed bytes before the framework buffers and parses the JSON."""

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        size = 0

        async def limited_receive() -> Message:
            nonlocal size
            message = await receive()
            size += len(message.get("body", b""))
            if size > BODY_LIMIT:
                raise HTTPException(413, detail=OVERSIZE["detail"])
            return message

        await self.app(scope, limited_receive, send)


def create_app() -> FastAPI:
    desk = SupportDesk()
    api = FastAPI(
        title="Parcel · Store support",
        version="1.0.0",
        description=(
            "Local example for a fictional shop. Use synthetic questions only. "
            "An operator result is a routing decision. No ticket is sent. "
            "The browser playground runs separately on GitHub Pages."
        ),
        license_info={
            "name": "MIT",
            "url": "https://github.com/DarkSoft010210/ai-rag-telegram-assistant/blob/main/LICENSE",
        },
        docs_url=None,
        redoc_url=None,
        redirect_slashes=False,
        servers=[{"url": "http://127.0.0.1:8000", "description": "Local development"}],
    )
    api.add_middleware(BodyLimit)

    @api.exception_handler(RequestValidationError)
    async def validation_error(_request: Request, _error: RequestValidationError) -> JSONResponse:
        # Framework validation details may contain the rejected message or a user-supplied key.
        return JSONResponse(status_code=422, content=INVALID)

    replies = {
        name: {"value": desk.resolve(query["question"], query.get("lang", "ru"))}
        for name, query in QUESTIONS.items()
        if name != "tooShort"
    }

    @api.post(
        "/api/support",
        operation_id="resolveShopQuestion",
        summary="Answer a shop question or flag it for review",
        description="Send JSON, up to 8192 bytes. The question is trimmed before length validation.",
        response_model=Annotated[HandbookAnswer | OperatorReview, Field(discriminator="route")],
        responses={
            200: {"content": {"application/json": {"examples": replies}}},
            400: {"model": Problem, "description": "Unreadable request body"},
            413: {
                "model": Problem,
                "description": "Body too large",
                "content": {"application/json": {"example": OVERSIZE}},
            },
            422: {
                "model": Problem,
                "description": "Invalid question or JSON",
                "content": {"application/json": {"examples": {"tooShort": {"value": INVALID}}}},
            },
        },
    )
    def support(req: Annotated[SupportRequest, Body(openapi_examples=REQUEST_EXAMPLES)]) -> dict:
        return desk.resolve(req.question, req.lang)

    return api
