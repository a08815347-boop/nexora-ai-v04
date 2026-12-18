import shutil, subprocess, ast
from pathlib import Path

def static_checks(project_dir: Path):
    results = []
    for f in project_dir.rglob("*.html"):
        content = f.read_text(encoding="utf-8", errors="replace").lower()
        ok = "<html" in content and "</html>" in content
        results.append({"file": str(f.relative_to(project_dir)), "check": "HTML básico", "status": "passed" if ok else "warning"})
    for f in project_dir.rglob("*.py"):
        try:
            ast.parse(f.read_text(encoding="utf-8"))
            results.append({"file": str(f.relative_to(project_dir)), "check": "Python AST", "status": "passed"})
        except SyntaxError as e:
            results.append({"file": str(f.relative_to(project_dir)), "check": "Python AST", "status": "failed", "detail": f"Linha {e.lineno}: {e.msg}"})
    if not results:
        results.append({"check": "Estrutura", "status": "passed", "detail": "Arquivos encontrados; sem verificador específico aplicável."})
    return results

def docker_check(project_dir: Path):
    if not shutil.which("docker"):
        return {"available": False, "message": "Docker não instalado; código não executado."}
    cmd = ["docker","run","--rm","--network","none","--memory","256m","--cpus","0.5","--pids-limit","64",
           "--read-only","--tmpfs","/tmp:rw,noexec,nosuid,size=32m","--cap-drop","ALL",
           "--security-opt","no-new-privileges","-v",f"{project_dir.resolve()}:/workspace:ro",
           "-w","/workspace","python:3.12-alpine","python","-c",
           "import pathlib,ast; fs=list(pathlib.Path('.').rglob('*.py')); [ast.parse(p.read_text()) for p in fs]; print('Python syntax OK:',len(fs))"]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=25)
        return {"available": True, "status": "passed" if p.returncode == 0 else "failed", "stdout": p.stdout[-1500:], "stderr": p.stderr[-1500:]}
    except subprocess.TimeoutExpired:
        return {"available": True, "status": "timeout"}
