from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.routes import bridge_routes, cards, delivery, inputs, jobs, recipients, retry, send, sessions


app = FastAPI(
    title="German Anki Helper API",
    version="0.1.0",
    description="Backend skeleton for session-scoped German Anki card generation and delivery.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def startup() -> None:
    from backend.db.database import create_all_tables

    await create_all_tables()


app.include_router(sessions.router)
app.include_router(inputs.router)
app.include_router(jobs.router)
app.include_router(cards.router)
app.include_router(send.router)
app.include_router(delivery.router)
app.include_router(bridge_routes.router)
app.include_router(retry.router)
app.include_router(recipients.router)


@app.get("/health", tags=["system"])
async def health() -> dict[str, str]:
    return {"status": "ok"}
