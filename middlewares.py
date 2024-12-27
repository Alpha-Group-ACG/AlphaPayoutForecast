from fastapi import FastAPI, status, HTTPException, Depends
from fastapi.openapi.utils import get_openapi
from fastapi import Request, status
from authentication import Authenticate
from fastapi.security.api_key import APIKeyHeader
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
from decouple import config

API_KEY = config("API_KEY")


class APIKeyAuthMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, excluded_paths=None):
        super().__init__(app)
        self.excluded_paths = excluded_paths or ["/docs", "/redoc", "/openapi.json"]

    async def dispatch(self, request: Request, call_next):
        if request.url.path in self.excluded_paths:
            return await call_next(request)

        api_key = request.headers.get("x-api-key")
        if api_key != API_KEY:
            return JSONResponse(status_code=401, content={"detail": "Unauthorized"})

        return await call_next(request)