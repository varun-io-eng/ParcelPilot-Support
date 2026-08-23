from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.db.store import data_store
from app.documents.index import doc_index
from app.routes.api import router

app = FastAPI(
    title="ParcelPilot Support Agent",
    version="1.0.0",
)

# Allow local development + deployed Render frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "https://parcelpilot-support1.onrender.com",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)


@app.on_event("startup")
def startup() -> None:
    data_store.load()
    doc_index.build()


@app.get("/")
def root() -> dict[str, str]:
    return {
        "service": "ParcelPilot Support Agent",
        "docs": "/docs",
    }
