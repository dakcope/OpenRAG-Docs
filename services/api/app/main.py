from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routers.documents import router as documents_router
from app.routers.anchors import router as anchors_router
from app.routers.files import router as files_router
from app.routers.health import router as health_router
from app.routers.search import router as search_router
from app.routers.status import router as status_router
from app.routers.chat import router as chat_router

app = FastAPI(title="MVP Doc Search API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(health_router, prefix="/api")
app.include_router(search_router, prefix="/api")
app.include_router(status_router, prefix="/api")
app.include_router(documents_router, prefix="/api")
app.include_router(anchors_router, prefix="/api")
app.include_router(files_router, prefix="/api")
app.include_router(chat_router, prefix="/api")

