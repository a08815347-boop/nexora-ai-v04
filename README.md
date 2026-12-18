# NEXORA AI 0.2 — Autonomous Development Agent

Web-first workspace for multi-file project generation, editing, HTML preview, checks and ZIP export.

## Run locally
```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# Set GEMINI_API_KEY in .env (server-side only)
uvicorn backend.main:app --reload
```
Open http://127.0.0.1:8000

The app works without a key for manual project editing and ZIP export. AI generation needs a Gemini API key.

## Safety
Generated code is never executed by the API process. Optional Docker checks use no network, resource limits and read-only project mounts. Public deployment still requires authentication, per-user isolation/quotas, durable storage, audit logs and a hardened execution service.

## Android
The agent can generate Android/Gradle source structure. APK builds need Android SDK/Gradle and signing configuration; those are not bundled into this web service.


## NEXORA AI 0.3 additions
- Technical planning endpoint: `POST /api/plan`
- Bounded repair loop: `POST /api/projects/{id}/autofix` with 1–3 attempts
- UI actions: Plan first, Auto-fix
- Repair loop reruns static checks and only writes validated relative paths within the project folder.
- Repair is limited to static diagnostics currently implemented; it is not yet a full browser QA or runtime debugger.


## v0.4 — Computer Mode

O Computer Mode executa um teste de navegador headless usando Playwright/Chromium contra a prévia local do próprio projeto. Ele verifica resposta HTTP, documento, título, erros JavaScript, erros de console e requisições que falharam, e salva uma captura de tela.

### Instalação do navegador
```bash
pip install -r requirements.txt
playwright install chromium
```
Inicie o servidor e abra `http://127.0.0.1:8000`. Se a aplicação estiver em outro endereço local, defina `NEXORA_LOCAL_BASE_URL` no ambiente do servidor.

### Limites de segurança
- O endpoint de teste aceita exclusivamente a rota local `/api/projects/<id>/preview`; não é um navegador para URLs arbitrárias nem um scanner de rede.
- O Chromium é executado headless no servidor que hospeda a NEXORA. Isso não controla o navegador ou os aplicativos do dispositivo do usuário.
- Para implantação pública, coloque autenticação e limites de uso na API antes de expor o serviço.
- O Computer Mode é um teste de fumaça, não substitui testes funcionais completos nem valida automaticamente todos os fluxos do produto.
- A integração Gemini continua no servidor. Nunca coloque chaves de API no frontend.

### Configuração do Computer Mode
Se Playwright/Chromium não estiver instalado, a interface informa os comandos necessários. O restante do estúdio continua funcionando.


## Deploy on Render (Android-friendly)
1. Put the contents of this folder in a GitHub repository.
2. In Render, choose **New > Blueprint** and connect that repository.
3. Render reads `render.yaml`; review the planned service and select the Free plan.
4. After deployment, add `GEMINI_API_KEY` under the service's Environment settings. Never place the key in frontend files or commit it to Git.
5. Open the generated `https://....onrender.com` address.

The free service is intended for prototypes. Its filesystem is ephemeral and the service sleeps after 15 minutes without traffic. Project files created inside NEXORA can be lost after restart/redeploy. Add persistent storage or external database/object storage before real use.

Computer Mode's Python Playwright package is installed, but Chromium is not installed automatically in this lightweight free deployment. The button will report that Chromium is unavailable until the browser binary and required system libraries are installed. The 512 MB free instance may be insufficient for reliable headless Chromium execution.
