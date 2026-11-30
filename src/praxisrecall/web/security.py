"""
Security headers of all responses (NFA-06).

The headers restrict the browser to resources of PraxisRecall itself,
forbid embedding the pages in frames and prevent caching of pages that
will later contain health data.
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
