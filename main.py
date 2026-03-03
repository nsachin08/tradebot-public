import os
import time
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI,Request
from fastapi.middleware.cors import CORSMiddleware

from api.middleware.middleware import ExceptionHandlerMiddleware
from api.router import router
from data.datafetchers import clear_cache
from utils.queueLogger import logger

# import time

@asynccontextmanager
async def lifespan(app: FastAPI):
    """ Startup and shutdown lifecycle handler. """
    logger.info("Application started successfully. ")
    yield
    clear_cache()
    logger.info("Application shut down successfully. ")


def create_app() -> FastAPI:
    app = FastAPI(
        title="TradeBot  Indian stock trading bot",
        description="FastAPI Application for handling TTS and database interactions",
        version="2.0.0",
        lifespan=lifespan
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:3000",
            "https://localhost:5173",
        ],  # Allow only the frontend (adjust if needed)
        allow_credentials=True,
        allow_methods=["*"],  # Allow all HTTP methods (GET, POST, etc.)
        allow_headers=["*"],  # Allow all headers
    )

    app.include_router(router.router)
    app.include_router(router.router_without_prefix)
    app.add_middleware(ExceptionHandlerMiddleware)
    return app


app = create_app()



@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    response.headers["X-Process-Time"] = f"{process_time:.4f}s"
    return response


if __name__ == "__main__":
    uvicorn.run(
        "main:app", 
        host="0.0.0.0",
        port=int(os.getenv("PORT", 8000)), 
        workers=int(os.getenv("WORKERS", 1)),
    )
