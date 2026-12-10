"""One error shape for the whole API: {"detail": <Arabic message>, "code": <machine code>}."""
from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


class AppError(Exception):
    def __init__(self, status: int, code: str, detail: str, headers: dict[str, str] | None = None) -> None:
        super().__init__(detail)
        self.status, self.code, self.detail, self.headers = status, code, detail, headers


def error_response(status: int, code: str, detail: str, headers: dict[str, str] | None = None) -> JSONResponse:
    return JSONResponse({"detail": detail, "code": code}, status_code=status, headers=headers)


NOT_AUTHENTICATED = ("not_authenticated", "يجب تسجيل الدخول أولاً")
CSRF_FAILED = ("csrf_failed", "فشل التحقق الأمني. أعد تحميل الصفحة وحاول مرة أخرى")
TOO_MANY_ATTEMPTS = ("too_many_attempts", "محاولات كثيرة فاشلة. حاول مرة أخرى بعد قليل")
FORBIDDEN = ("forbidden", "ليست لديك صلاحية لهذا الإجراء")
MUST_CHANGE_PASSWORD = ("must_change_password", "يجب تغيير كلمة المرور قبل المتابعة")


def too_many_attempts(retry_after: int) -> AppError:
    return AppError(429, *TOO_MANY_ATTEMPTS, headers={"Retry-After": str(retry_after)})


def install_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_request: Request, exc: AppError) -> JSONResponse:
        return error_response(exc.status, exc.code, exc.detail, exc.headers)

    @app.exception_handler(RequestValidationError)
    async def _validation(_request: Request, exc: RequestValidationError) -> JSONResponse:
        fields = [".".join(str(p) for p in e["loc"][1:]) for e in exc.errors()]
        body = {"detail": "البيانات المدخلة غير صالحة", "code": "validation_error", "fields": fields}
        return JSONResponse(body, status_code=422)

    @app.exception_handler(StarletteHTTPException)
    async def _http(_request: Request, exc: StarletteHTTPException) -> JSONResponse:
        known = {404: ("not_found", "غير موجود"), 405: ("method_not_allowed", "الطريقة غير مسموحة")}
        code, detail = known.get(exc.status_code, ("http_error", "حدث خطأ"))
        return error_response(exc.status_code, code, detail)
