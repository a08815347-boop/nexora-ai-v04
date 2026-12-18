import json
import httpx
from .config import GEMINI_API_KEY, GEMINI_MODEL

class ProviderError(Exception):
    pass

async def call_json(prompt: str) -> dict:
    if not GEMINI_API_KEY:
        raise ProviderError("GEMINI_API_KEY não configurada no servidor. Adicione-a ao .env.")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"
    payload = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"}
    }
    async with httpx.AsyncClient(timeout=120) as client:
        response = await client.post(url, params={"key": GEMINI_API_KEY}, json=payload)
    if response.status_code >= 400:
        raise ProviderError(f"Gemini retornou HTTP {response.status_code}: {response.text[:400]}")
    try:
        raw = response.json()["candidates"][0]["content"]["parts"][0]["text"]
        result = json.loads(raw)
    except Exception as exc:
        raise ProviderError("Resposta do Gemini não veio no formato JSON esperado.") from exc
    if not isinstance(result, dict):
        raise ProviderError("Resposta do agente fora do formato esperado.")
    return result

async def generate_project(prompt: str, target: str) -> dict:
    instructions = """
Você é o agente de engenharia da NEXORA AI. Responda SOMENTE JSON válido:
{"summary":"resumo","steps":["etapa"],"files":[{"path":"arquivo.ext","content":"conteúdo completo"}]}
Crie projeto funcional, inclua README.md e instruções de execução. Para web inclua index.html.
Para jogos web use Canvas/WebGL e controles mobile. Para Android gere estrutura Gradle plausível.
Não inclua segredos, tokens, credenciais, comandos destrutivos ou scripts de instalação.
No máximo 25 arquivos de texto.
"""
    return await call_json(f"Alvo: {target}\nPedido: {prompt}\n{instructions}")
