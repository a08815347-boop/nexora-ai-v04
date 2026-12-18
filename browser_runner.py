import asyncio, base64, os, re
from pathlib import Path
from datetime import datetime, timezone

async def browser_test(project_id: str, preview_url: str, output_dir: Path):
    """Run a bounded Playwright smoke test against this app's own preview endpoint."""
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        return {"available": False, "status": "unavailable",
                "message": "Playwright não instalado. Instale com: pip install playwright && playwright install chromium"}

    if not re.fullmatch(r"[a-f0-9]{12}", project_id):
        return {"available": True, "status": "blocked", "message": "ID de projeto inválido."}
    # Only allow loopback URLs: this endpoint must never become an arbitrary URL scanner.
    if not re.match(r"^https?://(127\.0\.0\.1|localhost)(:\d+)?/api/projects/[a-f0-9]{12}/preview$", preview_url):
        return {"available": True, "status": "blocked", "message": "O teste só pode abrir a prévia local deste projeto."}

    console_errors, page_errors, failed_requests = [], [], []
    output_dir.mkdir(parents=True, exist_ok=True)
    screenshot = output_dir / f"{project_id}-latest.png"
    async with async_playwright() as p:
        try:
            browser = await p.chromium.launch(headless=True)
        except Exception as e:
            return {"available": True, "status": "unavailable",
                    "message": "Chromium não está instalado. Execute: playwright install chromium",
                    "detail": str(e)[:500]}
        page = await browser.new_page(viewport={"width": 1365, "height": 900}, device_scale_factor=1)
        page.on("console", lambda msg: console_errors.append(msg.text[:400]) if msg.type == "error" else None)
        page.on("pageerror", lambda err: page_errors.append(str(err)[:400]))
        page.on("requestfailed", lambda req: failed_requests.append({"url": req.url[:300], "error": (req.failure or "")[:200]}))
        try:
            response = await page.goto(preview_url, wait_until="networkidle", timeout=12000)
            await page.screenshot(path=str(screenshot), full_page=True)
            title = await page.title()
            body_text = (await page.locator("body").inner_text())[:1500]
            status_code = response.status if response else None
            checks = [
                {"name": "HTTP da prévia", "status": "passed" if status_code == 200 else "failed", "detail": str(status_code)},
                {"name": "Documento carregado", "status": "passed" if await page.locator("body").count() else "failed"},
                {"name": "Título da página", "status": "passed" if bool(title.strip()) else "warning", "detail": title[:160]},
                {"name": "Erros JavaScript", "status": "failed" if page_errors else "passed", "detail": page_errors[:8]},
                {"name": "Erros no console", "status": "warning" if console_errors else "passed", "detail": console_errors[:8]},
                {"name": "Requisições falhas", "status": "warning" if failed_requests else "passed", "detail": failed_requests[:8]},
            ]
            failed = any(x["status"] == "failed" for x in checks)
            return {"available": True, "status": "failed" if failed else "passed",
                    "tested_at": datetime.now(timezone.utc).isoformat(),
                    "title": title, "body_excerpt": body_text, "checks": checks,
                    "screenshot": f"/api/projects/{project_id}/browser-screenshot",
                    "screenshot_path": str(screenshot)}
        except Exception as e:
            return {"available": True, "status": "failed", "message": str(e)[:700],
                    "console_errors": console_errors[:8], "page_errors": page_errors[:8]}
        finally:
            await browser.close()
