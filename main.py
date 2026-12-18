import os, sqlite3, secrets, time, base64, asyncio, json
from pathlib import Path
from typing import Optional
from fastapi import FastAPI, HTTPException, Depends, Header
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, EmailStr
from passlib.context import CryptContext
from jose import jwt, JWTError
from dotenv import load_dotenv
from openai import AsyncOpenAI
import httpx

load_dotenv()
ROOT = Path(__file__).parent
DB = Path(os.getenv('NEXORA_DB', ROOT.parent / 'nexora.db'))
SECRET = os.getenv('JWT_SECRET', 'development-only-change-this-secret')
ALGO = 'HS256'
pwd = CryptContext(schemes=['bcrypt'], deprecated='auto')
app = FastAPI(title='NEXORA AI API', version='0.1.0')
app.mount('/static', StaticFiles(directory=ROOT/'static'), name='static')

# SQLite is suitable for the starter deployment. Move to managed PostgreSQL for scale.
def db():
    c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; return c
with db() as c:
    c.execute('CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL, password TEXT NOT NULL, created_at INTEGER NOT NULL)')
    c.execute('CREATE TABLE IF NOT EXISTS chats (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, title TEXT NOT NULL, messages TEXT NOT NULL, updated_at INTEGER NOT NULL, FOREIGN KEY(user_id) REFERENCES users(id))')

class Register(BaseModel): email: EmailStr; password: str
class Login(BaseModel): email: EmailStr; password: str
class ChatRequest(BaseModel): message: str; history: list[dict] = []
class ResearchRequest(BaseModel): query: str
class NavigateRequest(BaseModel): url: str
class ClickRequest(BaseModel): selector: str
class TypeRequest(BaseModel): selector: str; text: str

sessions = {}  # Per-process browser sessions; use isolated workers/Redis for production.

async def current_user(authorization: Optional[str] = Header(default=None)):
    if not authorization or not authorization.startswith('Bearer '): raise HTTPException(401, 'Faça login para continuar.')
    try: data=jwt.decode(authorization[7:], SECRET, algorithms=[ALGO]); uid=int(data['sub'])
    except (JWTError, ValueError, KeyError): raise HTTPException(401, 'Sessão inválida ou expirada.')
    with db() as c: user=c.execute('SELECT id,email FROM users WHERE id=?',(uid,)).fetchone()
    if not user: raise HTTPException(401, 'Conta não encontrada.')
    return dict(user)

def token(user_id): return jwt.encode({'sub':str(user_id),'exp':int(time.time())+60*60*24*7}, SECRET, algorithm=ALGO)

def ai_client():
    key=os.getenv('OPENAI_API_KEY')
    if not key or key=='replace_me': raise HTTPException(503, 'Configure OPENAI_API_KEY no arquivo .env para ativar a IA.')
    return AsyncOpenAI(api_key=key, base_url=os.getenv('OPENAI_BASE_URL') or None)

@app.get('/')
async def home(): return FileResponse(ROOT/'static'/'index.html')
@app.get('/api/health')
async def health(): return {'status':'ok','product':'NEXORA AI','version':'0.1.0','ai_configured':bool(os.getenv('OPENAI_API_KEY') and os.getenv('OPENAI_API_KEY')!='replace_me')}
@app.post('/api/auth/register')
async def register(body:Register):
    if len(body.password)<10: raise HTTPException(400,'A senha precisa ter pelo menos 10 caracteres.')
    try:
        with db() as c:
            cur=c.execute('INSERT INTO users(email,password,created_at) VALUES(?,?,?)',(body.email.lower(),pwd.hash(body.password),int(time.time())))
            uid=cur.lastrowid
    except sqlite3.IntegrityError: raise HTTPException(409,'Este e-mail já possui uma conta.')
    return {'token':token(uid),'user':{'id':uid,'email':body.email.lower()}}
@app.post('/api/auth/login')
async def login(body:Login):
    with db() as c: user=c.execute('SELECT * FROM users WHERE email=?',(body.email.lower(),)).fetchone()
    if not user or not pwd.verify(body.password,user['password']): raise HTTPException(401,'E-mail ou senha incorretos.')
    return {'token':token(user['id']),'user':{'id':user['id'],'email':user['email']}}
@app.get('/api/me')
async def me(user=Depends(current_user)): return user

@app.post('/api/chat')
async def chat(body:ChatRequest,user=Depends(current_user)):
    if not body.message.strip(): raise HTTPException(400,'Escreva uma pergunta.')
    history=[{'role':m.get('role'),'content':str(m.get('content',''))[:12000]} for m in body.history[-12:] if m.get('role') in ('user','assistant')]
    try:
        client=ai_client(); res=await client.chat.completions.create(model=os.getenv('OPENAI_MODEL','gpt-4o-mini'),messages=[{'role':'system','content':'Você é a NEXORA AI, uma assistente precisa, útil e transparente. Responda no idioma do usuário. Não invente fontes, navegação ou ações realizadas.'},*history,{'role':'user','content':body.message}],temperature=0.4)
        return {'answer':res.choices[0].message.content or '', 'model':res.model}
    except HTTPException: raise
    except Exception as e: raise HTTPException(502,'O provedor de IA não respondeu. Verifique as configurações e tente novamente.')

@app.post('/api/research')
async def research(body:ResearchRequest,user=Depends(current_user)):
    key=os.getenv('TAVILY_API_KEY')
    if not key: raise HTTPException(503,'Configure TAVILY_API_KEY para habilitar pesquisa com fontes.')
    async with httpx.AsyncClient(timeout=25) as client:
        r=await client.post('https://api.tavily.com/search',json={'api_key':key,'query':body.query,'search_depth':'advanced','max_results':7,'include_answer':True})
        if r.status_code!=200: raise HTTPException(502,'O serviço de pesquisa falhou.')
        data=r.json()
    return {'answer':data.get('answer') or '', 'sources':[{'title':x.get('title'),'url':x.get('url'),'snippet':x.get('content','')[:900]} for x in data.get('results',[])]}

# Computer Mode: user-initiated browser only, restricted to public HTTP(S) sites.
def get_session(uid):
    s=sessions.get(uid)
    if not s: raise HTTPException(409,'Inicie uma sessão do Computer Mode primeiro.')
    return s
@app.post('/api/computer/start')
async def computer_start(user=Depends(current_user)):
    uid=user['id']
    if uid in sessions: return {'status':'already_running'}
    try:
        from playwright.async_api import async_playwright
        pw=await async_playwright().start(); browser=await pw.chromium.launch(headless=True,args=['--no-sandbox'])
        context=await browser.new_context(viewport={'width':1365,'height':900}, accept_downloads=False)
        page=await context.new_page(); sessions[uid]={'pw':pw,'browser':browser,'context':context,'page':page}
        return {'status':'started','message':'Navegador isolado iniciado.'}
    except Exception: raise HTTPException(503,'Computer Mode indisponível. Instale os navegadores Playwright no servidor.')
@app.post('/api/computer/navigate')
async def computer_navigate(body:NavigateRequest,user=Depends(current_user)):
    from urllib.parse import urlparse
    parsed=urlparse(body.url)
    if parsed.scheme not in ('http','https') or not parsed.hostname: raise HTTPException(400,'Informe uma URL pública HTTP ou HTTPS válida.')
    # Block obvious local/private destinations; production must additionally enforce network egress controls.
    host=parsed.hostname.lower()
    if host in ('localhost','127.0.0.1','0.0.0.0','::1') or host.endswith(('.local','.internal')): raise HTTPException(403,'Acesso a endereços locais não permitido.')
    page=get_session(user['id'])['page']
    try:
        await page.goto(body.url,wait_until='domcontentloaded',timeout=25000)
        return {'url':page.url,'title':await page.title(),'text':(await page.locator('body').inner_text())[:7000]}
    except Exception: raise HTTPException(502,'Não foi possível abrir essa página.')
@app.post('/api/computer/click')
async def computer_click(body:ClickRequest,user=Depends(current_user)):
    try:
        page=get_session(user['id'])['page']; await page.locator(body.selector).first.click(timeout=8000)
        return {'ok':True,'url':page.url,'title':await page.title()}
    except Exception: raise HTTPException(400,'Não foi possível clicar nesse seletor.')
@app.post('/api/computer/type')
async def computer_type(body:TypeRequest,user=Depends(current_user)):
    try:
        page=get_session(user['id'])['page']; await page.locator(body.selector).first.fill(body.text[:3000],timeout=8000)
        return {'ok':True}
    except Exception: raise HTTPException(400,'Não foi possível preencher esse campo.')
@app.get('/api/computer/screenshot')
async def computer_screenshot(user=Depends(current_user)):
    try:
        page=get_session(user['id'])['page']; data=await page.screenshot(type='png')
        return {'image':'data:image/png;base64,'+base64.b64encode(data).decode(),'url':page.url}
    except Exception: raise HTTPException(400,'Não foi possível capturar a tela.')
@app.post('/api/computer/stop')
async def computer_stop(user=Depends(current_user)):
    s=sessions.pop(user['id'],None)
    if s:
        await s['browser'].close(); await s['pw'].stop()
    return {'status':'stopped'}

@app.get('/api/chats')
async def chats(user=Depends(current_user)):
    with db() as c: rows=c.execute('SELECT id,title,updated_at FROM chats WHERE user_id=? ORDER BY updated_at DESC LIMIT 50',(user['id'],)).fetchall()
    return [dict(x) for x in rows]

class SaveChat(BaseModel):
    title: str
    messages: list[dict]

@app.post('/api/chats')
async def save_chat(body:SaveChat,user=Depends(current_user)):
    safe=[]
    for m in body.messages[-40:]:
        if m.get('role') in ('user','assistant'):
            safe.append({'role':m['role'],'content':str(m.get('content',''))[:12000]})
    if not safe: raise HTTPException(400,'Conversa vazia.')
    with db() as c:
        cur=c.execute('INSERT INTO chats(user_id,title,messages,updated_at) VALUES(?,?,?,?)',(user['id'],body.title[:100],json.dumps(safe,ensure_ascii=False),int(time.time())))
        return {'id':cur.lastrowid,'saved':True}

@app.get('/api/chats/{chat_id}')
async def get_chat(chat_id:int,user=Depends(current_user)):
    with db() as c: row=c.execute('SELECT id,title,messages FROM chats WHERE id=? AND user_id=?',(chat_id,user['id'])).fetchone()
    if not row: raise HTTPException(404,'Conversa não encontrada.')
    return {'id':row['id'],'title':row['title'],'messages':json.loads(row['messages'])}
