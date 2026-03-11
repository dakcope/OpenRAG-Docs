import asyncio
import os
import shutil
import subprocess
from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI(title="Converter")
lock = asyncio.Lock()


class ConvertRequest(BaseModel):
    input_path: str
    output_path: str


def _safe_resolve(path: str) -> Path:
    return Path(path).resolve()


def _ensure_under(root: Path, path: Path) -> None:
    if not path.is_relative_to(root):
        raise HTTPException(status_code=400, detail="Path outside allowed root")


@app.post("/convert")
async def convert(payload: ConvertRequest):
    docs_root = Path(os.getenv("DOCS_ROOT", "/data/docs")).resolve()
    previews_root = Path(os.getenv("PREVIEW_CACHE_DIR", "/data/previews")).resolve()

    input_path = _safe_resolve(payload.input_path)
    output_path = _safe_resolve(payload.output_path)

    _ensure_under(docs_root, input_path)
    _ensure_under(previews_root, output_path)

    if not input_path.exists() or not input_path.is_file():
        raise HTTPException(status_code=404, detail="Input file not found")

    temp_dir = previews_root / "tmp" / output_path.stem
    temp_dir.mkdir(parents=True, exist_ok=True)

    async with lock:
        try:
            subprocess.run(
                [
                    "soffice",
                    "--headless",
                    "--nologo",
                    "--nofirststartwizard",
                    "--convert-to",
                    "pdf",
                    "--outdir",
                    str(temp_dir),
                    str(input_path),
                ],
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
        except subprocess.CalledProcessError as exc:
            raise HTTPException(status_code=500, detail=exc.stderr.decode("utf-8", errors="ignore"))

        generated_pdf = temp_dir / f"{input_path.stem}.pdf"
        if not generated_pdf.exists():
            raise HTTPException(status_code=500, detail="Conversion produced no output")

        output_path.parent.mkdir(parents=True, exist_ok=True)
        if output_path.exists():
            output_path.unlink()
        shutil.move(str(generated_pdf), str(output_path))

    return {"status": "ok"}
