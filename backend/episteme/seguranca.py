"""Proteções do serviço local.

- O servidor escuta somente em 127.0.0.1 (ver principal.py).
- Cabeçalho Host restrito a 127.0.0.1/localhost na porta configurada (anti DNS rebinding).
- Token de sessão aleatório por execução, entregue por URL de entrada e guardado em
  cookie HttpOnly/SameSite=Strict. Toda rota /api exige o cookie.
- Requisições que alteram dados exigem o cabeçalho ``X-Episteme: 1`` e, se houver
  ``Origin``, que ele seja a própria origem local. Sem CORS.
- Cabeçalhos de segurança (CSP restritiva, nosniff, sem referrer, sem iframes).
"""

from __future__ import annotations

import secrets

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

COOKIE = "episteme_sessao"
METODOS_ESCRITA = {"POST", "PUT", "PATCH", "DELETE"}

CSP = "; ".join(
    [
        "default-src 'self'",
        "script-src 'self' 'wasm-unsafe-eval'",
        "style-src 'self' 'unsafe-inline'",
        "img-src 'self' data: blob:",
        "font-src 'self' data:",
        "worker-src 'self' blob:",
        "connect-src 'self'",
        "object-src 'none'",
        "frame-ancestors 'none'",
        "base-uri 'none'",
        "form-action 'self'",
    ]
)


def gerar_token() -> str:
    return secrets.token_urlsafe(32)


class MiddlewareSeguranca(BaseHTTPMiddleware):
    def __init__(self, app, porta: int, token: str):
        super().__init__(app)
        self.porta = porta
        self.token = token
        self.hosts = {f"127.0.0.1:{porta}", f"localhost:{porta}"}
        self.origens = {f"http://127.0.0.1:{porta}", f"http://localhost:{porta}"}

    def _recusar(self, status: int, mensagem: str) -> Response:
        return self._cabecalhos(JSONResponse({"detalhe": mensagem}, status_code=status))

    def _cabecalhos(self, resp: Response) -> Response:
        resp.headers["Content-Security-Policy"] = CSP
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["Referrer-Policy"] = "no-referrer"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Cross-Origin-Opener-Policy"] = "same-origin"
        resp.headers["Cross-Origin-Resource-Policy"] = "same-origin"
        return resp

    async def dispatch(self, request: Request, call_next):
        host = request.headers.get("host", "")
        if host not in self.hosts:
            return self._recusar(400, "Host não permitido.")

        caminho = request.url.path
        if caminho.startswith("/api"):
            cookie = request.cookies.get(COOKIE, "")
            if not cookie or not secrets.compare_digest(cookie, self.token):
                return self._recusar(401, "Sessão inválida. Abra o Episteme pelo atalho ou pelo script iniciar.")
            if request.method in METODOS_ESCRITA:
                if request.headers.get("x-episteme") != "1":
                    return self._recusar(403, "Requisição recusada (cabeçalho ausente).")
                origem = request.headers.get("origin")
                if origem is not None and origem not in self.origens:
                    return self._recusar(403, "Origem não permitida.")

        resp = await call_next(request)
        if caminho.startswith("/api"):
            resp.headers.setdefault("Cache-Control", "no-store")
        return self._cabecalhos(resp)
