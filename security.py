from pathlib import PurePosixPath
from fastapi import HTTPException
def safe_relative_path(raw: str) -> str:
    value = raw.replace(chr(92), "/").strip()
    p = PurePosixPath(value)
    if not value or p.is_absolute() or any(x in ("", ".", "..") for x in p.parts) or ":" in value:
        raise HTTPException(status_code=400, detail="Caminho de arquivo inválido.")
    return str(p)
def ensure_text_size(content: str, limit: int):
    if len(content.encode("utf-8")) > limit:
        raise HTTPException(status_code=413, detail="Arquivo excede o limite permitido.")
