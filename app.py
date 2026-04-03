"""NotebookLM MCP Server wrapper with Cookie Management Web UI.

Imports the fully-configured MCP server from notebooklm-mcp-cli,
adds a web UI for cookie management, and runs as HTTP server.

Usage:
    python app.py
    python app.py --port 9000
    python app.py --debug
"""

import argparse
import logging
import time

from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse

from notebooklm_tools.mcp.server import mcp  # All 40+ tools already registered

logger = logging.getLogger("notebooklm-docker")

# =============================================================================
# HTML UI
# =============================================================================

COOKIE_UI_HTML = """\
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>NotebookLM MCP — Cookie Manager</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', system-ui, sans-serif;
    background: #0f1117; color: #e1e4e8; min-height: 100vh;
    display: flex; justify-content: center; padding: 2rem 1rem;
  }
  .container { max-width: 640px; width: 100%; }
  h1 { font-size: 1.4rem; margin-bottom: 0.5rem; color: #f0f3f6; }
  .subtitle { color: #8b949e; font-size: 0.85rem; margin-bottom: 1.5rem; }

  /* Status card */
  .status-card {
    background: #161b22; border: 1px solid #30363d; border-radius: 8px;
    padding: 1rem 1.2rem; margin-bottom: 1.5rem;
  }
  .status-row { display: flex; align-items: center; gap: 0.6rem; }
  .badge {
    display: inline-block; padding: 2px 10px; border-radius: 12px;
    font-size: 0.75rem; font-weight: 600; text-transform: uppercase;
  }
  .badge-ok { background: #1a7f37; color: #fff; }
  .badge-no { background: #da3633; color: #fff; }
  .badge-loading { background: #565656; color: #ccc; }
  .status-detail { color: #8b949e; font-size: 0.8rem; margin-top: 0.5rem; }

  /* Cookie input */
  .input-section {
    background: #161b22; border: 1px solid #30363d; border-radius: 8px;
    padding: 1.2rem; margin-bottom: 1.5rem;
  }
  label { display: block; font-size: 0.85rem; font-weight: 600; margin-bottom: 0.5rem; }
  textarea {
    width: 100%; min-height: 120px; padding: 0.7rem; border-radius: 6px;
    border: 1px solid #30363d; background: #0d1117; color: #c9d1d9;
    font-family: 'SF Mono', 'Fira Code', monospace; font-size: 0.8rem;
    resize: vertical; outline: none; transition: border-color 0.15s;
  }
  textarea:focus { border-color: #58a6ff; }
  textarea::placeholder { color: #484f58; }

  .btn {
    display: inline-flex; align-items: center; gap: 0.4rem;
    padding: 0.55rem 1.2rem; border-radius: 6px; border: none;
    font-size: 0.85rem; font-weight: 600; cursor: pointer;
    transition: background 0.15s;
  }
  .btn-primary { background: #238636; color: #fff; }
  .btn-primary:hover { background: #2ea043; }
  .btn-primary:disabled { background: #1a3a1a; color: #5a5a5a; cursor: not-allowed; }
  .btn-row { margin-top: 0.8rem; }

  /* Result message */
  .result { margin-top: 1rem; padding: 0.7rem 1rem; border-radius: 6px; font-size: 0.83rem; display: none; }
  .result-ok { background: #0d2818; border: 1px solid #1a7f37; color: #56d364; }
  .result-err { background: #2d1117; border: 1px solid #da3633; color: #f85149; }

  /* Instructions */
  .instructions {
    background: #161b22; border: 1px solid #30363d; border-radius: 8px;
    padding: 1.2rem;
  }
  .instructions h2 { font-size: 0.95rem; margin-bottom: 0.7rem; }
  .instructions ol { padding-left: 1.4rem; }
  .instructions li { font-size: 0.82rem; color: #8b949e; margin-bottom: 0.5rem; line-height: 1.5; }
  .instructions code {
    background: #0d1117; padding: 1px 5px; border-radius: 3px;
    font-family: 'SF Mono', 'Fira Code', monospace; font-size: 0.78rem; color: #c9d1d9;
  }
</style>
</head>
<body>
<div class="container">
  <h1>NotebookLM MCP</h1>
  <p class="subtitle">Cookie Manager</p>

  <!-- Status -->
  <div class="status-card">
    <div class="status-row">
      <span>Status:</span>
      <span id="badge" class="badge badge-loading">checking...</span>
    </div>
    <div id="status-detail" class="status-detail"></div>
  </div>

  <!-- Cookie Input -->
  <div class="input-section">
    <label for="cookies">Cookie Header</label>
    <textarea id="cookies" placeholder="Paste cookie header from Chrome DevTools here...&#10;&#10;Example: SID=abc123; HSID=def456; SSID=ghi789; ..."></textarea>
    <div class="btn-row">
      <button id="save-btn" class="btn btn-primary" onclick="saveCookies()">Save Cookies</button>
    </div>
    <div id="result" class="result"></div>
  </div>

  <!-- Instructions -->
  <div class="instructions">
    <h2>How to get cookies</h2>
    <ol>
      <li>Open <code>notebooklm.google.com</code> in Chrome and log in</li>
      <li>Open DevTools: <code>F12</code> or <code>Ctrl+Shift+I</code></li>
      <li>Go to <strong>Network</strong> tab</li>
      <li>Reload the page, click any request to <code>notebooklm.google.com</code></li>
      <li>In the <strong>Headers</strong> tab, find <strong>Cookie</strong> under Request Headers</li>
      <li>Copy the entire cookie value and paste it above</li>
    </ol>
  </div>
</div>

<script>
async function checkStatus() {
  const badge = document.getElementById('badge');
  const detail = document.getElementById('status-detail');
  try {
    const r = await fetch('/api/auth/status');
    const d = await r.json();
    if (d.authenticated) {
      badge.textContent = 'authenticated';
      badge.className = 'badge badge-ok';
      const parts = [];
      if (d.cookie_count) parts.push(d.cookie_count + ' cookies');
      if (d.age_hours !== null) parts.push('age: ' + d.age_hours.toFixed(1) + 'h');
      detail.textContent = parts.join(' · ');
    } else {
      badge.textContent = 'not authenticated';
      badge.className = 'badge badge-no';
      detail.textContent = 'Paste your cookies below to get started.';
    }
  } catch (e) {
    badge.textContent = 'error';
    badge.className = 'badge badge-no';
    detail.textContent = e.message;
  }
}

async function saveCookies() {
  const btn = document.getElementById('save-btn');
  const result = document.getElementById('result');
  const cookies = document.getElementById('cookies').value.trim();

  if (!cookies) { showResult(result, 'Please paste a cookie header.', false); return; }

  btn.disabled = true;
  btn.textContent = 'Saving...';
  try {
    const r = await fetch('/api/auth/cookies', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ cookies })
    });
    const d = await r.json();
    if (d.status === 'success') {
      showResult(result, d.message, true);
      checkStatus();
    } else {
      showResult(result, d.error || 'Unknown error', false);
    }
  } catch (e) {
    showResult(result, e.message, false);
  } finally {
    btn.disabled = false;
    btn.textContent = 'Save Cookies';
  }
}

function showResult(el, msg, ok) {
  el.textContent = msg;
  el.className = 'result ' + (ok ? 'result-ok' : 'result-err');
  el.style.display = 'block';
}

checkStatus();
</script>
</body>
</html>
"""

# =============================================================================
# Custom Routes
# =============================================================================


@mcp.custom_route("/ui", methods=["GET"])
async def cookie_ui(request: Request) -> HTMLResponse:
    """Serve the cookie management UI."""
    return HTMLResponse(COOKIE_UI_HTML)


@mcp.custom_route("/api/auth/status", methods=["GET"])
async def auth_status(request: Request) -> JSONResponse:
    """Return current authentication status."""
    try:
        from notebooklm_tools.core.auth import load_cached_tokens

        tokens = load_cached_tokens()
        if tokens and tokens.cookies:
            age_hours = (time.time() - tokens.extracted_at) / 3600 if tokens.extracted_at else None
            return JSONResponse({
                "authenticated": True,
                "cookie_count": len(tokens.cookies),
                "extracted_at": tokens.extracted_at,
                "age_hours": round(age_hours, 2) if age_hours is not None else None,
            })
        return JSONResponse({
            "authenticated": False,
            "cookie_count": 0,
            "extracted_at": None,
            "age_hours": None,
        })
    except Exception as e:
        return JSONResponse({"authenticated": False, "error": str(e)}, status_code=500)


@mcp.custom_route("/api/auth/cookies", methods=["POST"])
async def save_cookies(request: Request) -> JSONResponse:
    """Save cookies submitted from the UI.

    Bypasses upstream ESSENTIAL_COOKIES filter to keep ALL cookies,
    especially OSID/__Secure-OSID required for NotebookLM page auth.
    """
    try:
        body = await request.json()
        cookie_str = body.get("cookies", "")
        if not cookie_str:
            return JSONResponse({"status": "error", "error": "No cookies provided."}, status_code=400)

        from notebooklm_tools.core.auth import AuthTokens, save_tokens_to_cache
        from notebooklm_tools.mcp.tools._utils import reset_client

        # Parse cookie header string → dict (keep ALL cookies, no filter)
        all_cookies: dict[str, str] = {}
        for part in cookie_str.split("; "):
            if "=" in part:
                key, value = part.split("=", 1)
                all_cookies[key.strip()] = value.strip()

        # Validate minimum required cookies
        required = ["SID", "HSID", "SSID", "APISID", "SAPISID"]
        missing = [c for c in required if c not in all_cookies]
        if missing:
            return JSONResponse(
                {"status": "error", "error": f"Missing required cookies: {missing}"},
                status_code=400,
            )

        # Save ALL cookies (not just essential — OSID is critical)
        tokens = AuthTokens(
            cookies=all_cookies,
            csrf_token="",
            session_id="",
            build_label="",
            extracted_at=time.time(),
        )
        save_tokens_to_cache(tokens)
        reset_client()

        return JSONResponse({
            "status": "success",
            "message": f"Saved {len(all_cookies)} cookies. CSRF token will be auto-extracted on first API call.",
        })
    except Exception as e:
        return JSONResponse({"status": "error", "error": str(e)}, status_code=500)


# =============================================================================
# Entry Point
# =============================================================================

def main():
    parser = argparse.ArgumentParser(description="NotebookLM MCP Server with Cookie UI")
    parser.add_argument("--host", default="0.0.0.0", help="Host to bind (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=8000, help="Port (default: 8000)")
    parser.add_argument("--debug", action="store_true", help="Enable debug logging")
    args = parser.parse_args()

    if args.debug:
        logging.basicConfig(level=logging.DEBUG, format="%(asctime)s %(name)s %(levelname)s %(message)s")

    mcp.run(
        transport="streamable-http",
        host=args.host,
        port=args.port,
        path="/mcp",
        show_banner=False,
    )


if __name__ == "__main__":
    main()
