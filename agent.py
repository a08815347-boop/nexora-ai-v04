from pathlib import Path
from fastapi import HTTPException
from .config import MAX_PROJECT_FILES, MAX_FILE_BYTES
from .security import safe_relative_path, ensure_text_size
from .providers import generate_project

async def build(project_dir: Path, prompt: str, target: str):
    result = await generate_project(prompt, target)
    generated = result["files"]
    if not generated or len(generated) > min(MAX_PROJECT_FILES, 25):
        raise HTTPException(status_code=422, detail="Quantidade inválida de arquivos gerados.")
    written = []
    for item in generated:
        if not isinstance(item, dict) or not isinstance(item.get("path"), str) or not isinstance(item.get("content"), str):
            raise HTTPException(status_code=422, detail="Arquivo gerado malformado.")
        rel = safe_relative_path(item["path"])
        content = item["content"]
        ensure_text_size(content, MAX_FILE_BYTES)
        dest = (project_dir / rel).resolve()
        if project_dir.resolve() not in dest.parents:
            raise HTTPException(status_code=400, detail="Tentativa de sair da pasta do projeto bloqueada.")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content, encoding="utf-8")
        written.append({"path": rel, "bytes": len(content.encode("utf-8"))})
    return {"summary": result.get("summary", ""), "steps": result.get("steps", []), "files": written}


async def create_plan(prompt: str, target: str):
    from .providers import call_json
    request = f"""
Você é arquiteto de software da NEXORA AI. Crie um plano técnico executável para o pedido.
Responda somente JSON: {{"title":"...","architecture":["..."],"milestones":[{{"name":"...","tasks":["..."],"acceptance_criteria":["..."]}}],"risks":["..."]}}
Alvo: {target}
Pedido: {prompt}
Seja específico, incremental e priorize ferramentas gratuitas.
"""
    result = await call_json(request)
    if not isinstance(result.get("milestones"), list):
        raise HTTPException(status_code=502, detail="Plano retornado em formato inválido.")
    return result

async def auto_repair(project_dir: Path, max_attempts: int = 2):
    from .providers import call_json
    from .runner import static_checks
    history = []
    for attempt in range(1, max_attempts + 1):
        diagnostics = static_checks(project_dir)
        failures = [x for x in diagnostics if x.get("status") in ("failed", "warning")]
        if not failures:
            return {"success": True, "attempts": attempt - 1, "history": history, "checks": diagnostics}
        snapshots = []
        for f in project_dir.rglob("*"):
            if f.is_file() and f.name != ".nexora.json" and f.stat().st_size <= MAX_FILE_BYTES:
                try:
                    snapshots.append({"path": str(f.relative_to(project_dir)), "content": f.read_text(encoding="utf-8")})
                except UnicodeDecodeError:
                    continue
        prompt = f"""
Você é engenheiro de software sênior. Corrija os problemas encontrados sem reescrever partes não relacionadas.
Responda somente JSON: {{"summary":"...","files":[{{"path":"...","content":"conteúdo completo corrigido"}}]}}
Diagnósticos: {failures}
Arquivos atuais: {snapshots}
Regras: altere somente arquivos necessários; não adicione dependências externas desnecessárias;
não inclua segredos, scripts destrutivos ou comandos de instalação.
"""
        result = await call_json(prompt)
        changes = result.get("files", [])
        if not isinstance(changes, list) or len(changes) > min(MAX_PROJECT_FILES, 25):
            raise HTTPException(status_code=502, detail="Resposta de correção inválida.")
        changed = []
        for item in changes:
            if not isinstance(item, dict) or not isinstance(item.get("path"), str) or not isinstance(item.get("content"), str):
                continue
            rel = safe_relative_path(item["path"])
            ensure_text_size(item["content"], MAX_FILE_BYTES)
            dest = (project_dir / rel).resolve()
            if project_dir.resolve() not in dest.parents:
                raise HTTPException(status_code=400, detail="Caminho bloqueado durante correção.")
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(item["content"], encoding="utf-8")
            changed.append(rel)
        history.append({"attempt": attempt, "summary": result.get("summary", ""), "changed_files": changed})
        if not changed:
            break
    final_checks = static_checks(project_dir)
    return {"success": not any(x.get("status") in ("failed", "warning") for x in final_checks),
            "attempts": len(history), "history": history, "checks": final_checks}
