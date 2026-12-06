from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.moodle_client import MoodleError
from app.routers import moodle, tracking

app = FastAPI(title="Moodle API")

app.include_router(moodle.router)
app.include_router(tracking.router)


@app.exception_handler(MoodleError)
async def moodle_error_handler(request: Request, exc: MoodleError):
    return JSONResponse(
        status_code=502,
        content={"detail": str(exc), "moodle_errorcode": exc.errorcode},
    )