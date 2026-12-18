# NEXORA AI — starter 0.1.0

Plataforma web multiusuário com cadastro/login, chat por modelo compatível com OpenAI, pesquisa via Tavily e Computer Mode controlado com Playwright.

## Rodar localmente

1. Instale Docker + Docker Compose.
2. Copie `.env.example` para `.env` e configure `OPENAI_API_KEY`, `JWT_SECRET` e opcionalmente `TAVILY_API_KEY`.
3. Execute `docker compose up --build`.
4. Abra `http://localhost:8000`.

Alternativa sem Docker: `pip install -r requirements.txt`, `playwright install chromium` e `uvicorn app.main:app --reload`.

## Recursos incluídos

- Cadastro e login com senha hash e token JWT.
- Chat com histórico em memória no navegador.
- Deep Research com Tavily (chave opcional).
- Computer Mode com navegador isolado por usuário e controles de navegação, clique, preenchimento e captura.
- Interface responsiva em português.

## Antes de produção — obrigatório

Este é um MVP técnico, não um serviço pronto para exposição pública. Configure HTTPS, `JWT_SECRET` aleatório e forte, banco PostgreSQL, rate limiting, verificação de e-mail, recuperação de senha, política de privacidade, termos, logs/auditoria e backups. Execute navegadores em workers/containers efêmeros separados, com isolamento por usuário, limites de CPU/memória/tempo, proxy de saída e bloqueio de IPs privados/metadata (proteção SSRF). Não exponha o serviço de browser à internet sem essas proteções. Adicione consentimento explícito antes de ações irreversíveis. O Computer Mode atual é uma interface de automação assistida por seletores, não um agente autônomo que entende visualmente qualquer tela.

## Configuração de IA

`OPENAI_BASE_URL` aceita endpoints compatíveis com a API Chat Completions. `OPENAI_MODEL` seleciona o modelo. A chave fica exclusivamente no servidor.

## Pesquisa

Configure `TAVILY_API_KEY` para habilitar resultados com fontes e links. Sem a chave, o endpoint informa que o recurso ainda não está configurado.
