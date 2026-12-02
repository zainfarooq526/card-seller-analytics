from fastapi import FastAPI
from starlette.middleware.sessions import SessionMiddleware

from app import ai, auth, dashboard, forecast, imports, items
from app.config import get_settings

settings = get_settings()

app = FastAPI(title="Card Seller Analytics")
app.add_middleware(
    SessionMiddleware,
    secret_key=settings.secret_key,
    session_cookie="session",
    same_site="lax",
    https_only=settings.cookie_secure,
    max_age=14 * 24 * 3600,
)
for module in (auth, imports, dashboard, items, forecast, ai):
    app.include_router(module.router)


@app.get("/api/health")
def health():
    return {"status": "ok"}
