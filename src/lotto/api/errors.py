"""RFC 9457 Problem Details error model and FastAPI exception handlers."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException

PROBLEM_MEDIA_TYPE = "application/problem+json"


class ProblemDetails(BaseModel):
    """RFC 9457 Problem Details payload."""

    type: str = "about:blank"
    title: str
    status: int
    detail: str
    instance: str


class ApiError(Exception):
    """Domain/application error rendered as RFC 9457 Problem Details."""

    def __init__(
        self,
        status_code: int,
        title: str,
        detail: str,
        *,
        error_type: str = "about:blank",
    ) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.title = title
        self.detail = detail
        self.error_type = error_type


def _problem_response(
    request: Request,
    *,
    status_code: int,
    title: str,
    detail: str,
    error_type: str = "about:blank",
) -> JSONResponse:
    body = ProblemDetails(
        type=error_type,
        title=title,
        status=status_code,
        detail=detail,
        instance=str(request.url.path),
    )
    return JSONResponse(
        status_code=status_code,
        content=body.model_dump(),
        media_type=PROBLEM_MEDIA_TYPE,
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Attach RFC 9457 handlers for domain, HTTP, and validation errors."""

    async def handle_api_error(request: Request, exc: Exception) -> JSONResponse:
        assert isinstance(exc, ApiError)
        return _problem_response(
            request,
            status_code=exc.status_code,
            title=exc.title,
            detail=exc.detail,
            error_type=exc.error_type,
        )

    async def handle_http_exception(request: Request, exc: Exception) -> JSONResponse:
        assert isinstance(exc, StarletteHTTPException)
        return _problem_response(
            request,
            status_code=exc.status_code,
            title="HTTP Error",
            detail=str(exc.detail),
        )

    async def handle_validation_error(request: Request, exc: Exception) -> JSONResponse:
        assert isinstance(exc, RequestValidationError)
        parts = [
            f"{'.'.join(str(part) for part in err['loc'])}: {err['msg']}" for err in exc.errors()
        ]
        return _problem_response(
            request,
            status_code=422,
            title="Validation Error",
            detail="; ".join(parts),
            error_type="urn:lotto:error:validation",
        )

    app.add_exception_handler(ApiError, handle_api_error)
    app.add_exception_handler(StarletteHTTPException, handle_http_exception)
    app.add_exception_handler(RequestValidationError, handle_validation_error)
