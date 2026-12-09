"""
Security headers of all responses (NFA-06).

The headers restrict the browser to resources of PraxisRecall itself,
forbid embedding the pages in frames and prevent caching of pages that
will later contain health data. Static files contain no personal data;
the browser keeps them for a year, so a page change needs no request
for style sheet, script and fonts and shows text in the right font at
once (Ä-30, AE-34). Their URLs carry a fingerprint (assets.py), so an
update still reaches every browser.
"""

from flask import Flask, Response, request

#: Content Security Policy: only own scripts, styles, fonts and images.
CONTENT_SECURITY_POLICY = "; ".join(
    (
        "default-src 'self'",
        "script-src 'self'",
        "style-src 'self'",
        "img-src 'self' data:",
        "font-src 'self'",
        "object-src 'none'",
        "base-uri 'none'",
        "form-action 'self'",
        "frame-ancestors 'none'",
    )
)

#: Caching of static files: one year, also in a shared cache.
STATIC_CACHE_CONTROL = "public, max-age=31536000"
_CACHEABLE_STATUS = frozenset({200, 304})

_STATIC_HEADERS = {
    "Content-Security-Policy": CONTENT_SECURITY_POLICY,
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Opener-Policy": "same-origin",
}


def add_security_headers(response: Response) -> Response:
    """
    Add the security headers to a response (after_request handler).

    input arguments:
    - response: response of a view
    dependencies:
    - flask.request (requires a request context)
    output arguments:
    The response with security headers
    """
    for name, value in _STATIC_HEADERS.items():
        response.headers.setdefault(name, value)
    if request.endpoint != "static":
        response.headers["Cache-Control"] = "no-store"
    elif response.status_code in _CACHEABLE_STATUS:
        response.headers["Cache-Control"] = STATIC_CACHE_CONTROL
    return response


def register_security(app: Flask) -> None:
    """
    Register the security headers and cookie settings of the application.

    input arguments:
    - app: Flask application
    dependencies:
    - add_security_headers
    output arguments:
    none
    """
    app.config.update(
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Strict",
        # Without TLS on 127.0.0.1 the Secure flag would block the
        # cookie; it follows with HTTPS in the practice network (NFA-20).
        SESSION_COOKIE_SECURE=False,
        MAX_CONTENT_LENGTH=1024 * 1024,
    )
    app.after_request(add_security_headers)
