import time

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from api.middleware.exception import ERROR_MAP


class ExceptionHandlerMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        start_time = time.time()
        try:
            response = await call_next(request)
        except Exception as e:
            exception_name = e.__class__.__name__
            status_code = ERROR_MAP.get(exception_name, 500)
            response = JSONResponse(
                status_code=status_code,
                content={"error": exception_name, "message": str(e)},
            )
        finally:
            process_time = time.time() - start_time
            response.headers["X-Process-Time"] = "{:.4f}".format(process_time)

        return response
