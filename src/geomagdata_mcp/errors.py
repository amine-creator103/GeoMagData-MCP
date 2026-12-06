from typing import Literal

from pydantic import BaseModel

ErrorCode = Literal[
    "invalid_query",
    "no_data",
    "not_found",
    "unsupported_parameter",
    "schema_drift",
    "timeout",
    "rate_limit",
    "upstream",
    "partial",
    "limit",
    "incompatible",
    "unavailable",
]


class ErrorResult(BaseModel):
    code: ErrorCode
    message: str
    retryable: bool = False
    http_status: int | None = None
    hapi_status: int | None = None
    request_id: str | None = None


class GeoError(Exception):
    def __init__(
        self,
        code: ErrorCode,
        message: str,
        *,
        retryable: bool = False,
        http_status: int | None = None,
        hapi_status: int | None = None,
        request_id: str | None = None,
    ):
        super().__init__(message)
        self.result = ErrorResult(
            code=code,
            message=message,
            retryable=retryable,
            http_status=http_status,
            hapi_status=hapi_status,
            request_id=request_id,
        )
