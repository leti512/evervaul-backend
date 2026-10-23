from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import cards, cards2, hello

app = FastAPI(title="Evervault API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(hello.router)
app.include_router(cards.router)
app.include_router(cards2.router)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)
