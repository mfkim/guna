"""RFC 9457 Problem Details error contract for FastAPI."""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

PROBLEM_MEDIA_TYPE = "application/problem+json"


class ApiError(Exception):
    """Structured HTTP error rendered as RFC 9457 problem JSON."""

    def __init__(
        self,
        status: int,
        title: str,
        detail: str,
        *,
        error_type: str = "about:blank",
    ) -> None:
        super().__init__(detail)
        self.status = status
        self.title = title
        self.detail = detail
        self.error_type = error_type


def register_exception_handlers(app: FastAPI) -> None:
    """Install structured RFC 9457 handlers on ``app``."""

    @app.exception_handler(ApiError)
    async def handle_api_error(request: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status,
            media_type=PROBLEM_MEDIA_TYPE,
            content={
                "type": exc.error_type,
                "title": exc.title,
                "status": exc.status,
                "detail": exc.detail,
                "instance": str(request.url.path),
            },
        )
