from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import Document
from app.db.session import get_db

router = APIRouter()


@router.get("/status")
def get_status(db: Session = Depends(get_db)):
    total_documents = db.execute(select(func.count()).select_from(Document)).scalar_one()
    indexed = db.execute(select(func.count()).select_from(Document).where(Document.status == "INDEXED")).scalar_one()
    discovered = db.execute(
        select(func.count()).select_from(Document).where(Document.status == "DISCOVERED")
    ).scalar_one()
    missing = db.execute(select(func.count()).select_from(Document).where(Document.status == "MISSING")).scalar_one()
    errors = db.execute(select(func.count()).select_from(Document).where(Document.status == "ERROR")).scalar_one()

    return {
        "total_documents": int(total_documents),
        "indexed": int(indexed),
        "discovered": int(discovered),
        "missing": int(missing),
        "errors": int(errors),
    }
