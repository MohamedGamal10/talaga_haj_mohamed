"""One error shape for the whole API: {"detail": <Arabic message>, "code": <machine code>}."""
from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


class AppError(Exception):
    def __init__(self, status: int, code: str, detail: str, headers: dict[str, str] | None = None,
                 extra: dict[str, object] | None = None) -> None:
        super().__init__(detail)
        self.status, self.code, self.detail, self.headers, self.extra = status, code, detail, headers, extra


def error_response(status: int, code: str, detail: str, headers: dict[str, str] | None = None,
                   extra: dict[str, object] | None = None) -> JSONResponse:
    return JSONResponse({"detail": detail, "code": code, **(extra or {})}, status_code=status, headers=headers)


NOT_AUTHENTICATED = ("not_authenticated", "يجب تسجيل الدخول أولاً")
CSRF_FAILED = ("csrf_failed", "فشل التحقق الأمني. أعد تحميل الصفحة وحاول مرة أخرى")
TOO_MANY_ATTEMPTS = ("too_many_attempts", "محاولات كثيرة فاشلة. حاول مرة أخرى بعد قليل")
FORBIDDEN = ("forbidden", "ليست لديك صلاحية لهذا الإجراء")
MUST_CHANGE_PASSWORD = ("must_change_password", "يجب تغيير كلمة المرور قبل المتابعة")
NAME_REQUIRED = "الاسم مطلوب"  # raised as ValueError inside validators; the 422 handler shows it as `detail`
NOT_FOUND = ("not_found", "غير موجود")
IN_USE_SELLER = ("in_use", "لا يمكن حذف البائع لأنه مستخدم في حركات دخول أو خروج")
IN_USE_BUYER = ("in_use", "لا يمكن حذف المشتري لأنه مستخدم في حركات خروج")
IN_USE_POTATO_TYPE = ("in_use", "لا يمكن حذف النوع لأنه مستخدم في حركات دخول أو خروج")


def too_many_attempts(retry_after: int) -> AppError:
    return AppError(429, *TOO_MANY_ATTEMPTS, headers={"Retry-After": str(retry_after)})


def install_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_request: Request, exc: AppError) -> JSONResponse:
        return error_response(exc.status, exc.code, exc.detail, exc.headers, exc.extra)

    @app.exception_handler(RequestValidationError)
    async def _validation(_request: Request, exc: RequestValidationError) -> JSONResponse:
        fields = [".".join(str(p) for p in e["loc"][1:]) for e in exc.errors()]
        # A validator that raises ValueError("<Arabic message>") has its own message shown.
        own = [str(e["ctx"]["error"]) for e in exc.errors() if isinstance(e.get("ctx", {}).get("error"), ValueError)]
        body = {"detail": own[0] if own else "البيانات المدخلة غير صالحة", "code": "validation_error", "fields": fields}
        return JSONResponse(body, status_code=422)

    @app.exception_handler(StarletteHTTPException)
    async def _http(_request: Request, exc: StarletteHTTPException) -> JSONResponse:
        known = {404: ("not_found", "غير موجود"), 405: ("method_not_allowed", "الطريقة غير مسموحة")}
        code, detail = known.get(exc.status_code, ("http_error", "حدث خطأ"))
        return error_response(exc.status_code, code, detail)

<<<<<<< HEAD

# Exits (ticket #9)
INSUFFICIENT_STOCK = ("insufficient_stock", "الكمية المطلوبة أكبر من المخزون المتاح")
STOCK_SACKS_WARNING = "عدد الشكاير أكبر من المتاح في المخزون"
WEIGHT_POSITIVE = "الوزن يجب أن يكون أكبر من صفر"
SACKS_POSITIVE = "عدد الشكاير يجب أن يكون أكبر من صفر"
PRICE_POSITIVE = "السعر يجب أن يكون أكبر من صفر"
PRICE_REQUIRED = ("price_required", "السعر مطلوب")
CHAMBER_POSITIVE = "رقم العنبر يجب أن يكون أكبر من صفر"
UNKNOWN_REFERENCE = ("unknown_reference", "البائع أو المشتري أو النوع غير موجود")
=======
# Entries
WEIGHT_POSITIVE = "الوزن يجب أن يكون أكبر من صفر"
SACKS_POSITIVE = "عدد الأكياس يجب أن يكون أكبر من صفر"
CHAMBER_POSITIVE = "رقم العنبر يجب أن يكون أكبر من صفر"
UNKNOWN_SELLER = "البائع غير موجود"
UNKNOWN_POTATO_TYPE = "نوع البطاطس غير موجود"
>>>>>>> phase-1-crud
