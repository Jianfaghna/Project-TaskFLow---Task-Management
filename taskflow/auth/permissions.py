# FILE | Pemeriksaan sesi dan otorisasi

from functools import wraps

from flask import g, redirect, request, session, url_for

from taskflow.extensions import db
from taskflow.models import User
from taskflow.responses import error_response


# BAGIAN | Proteksi akses pengguna yang belum login
def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            if request.path.startswith("/api/"):
                return error_response("AUTH_REQUIRED", "Silakan login terlebih dahulu.", 401)
            return redirect(url_for("pages.login"))
        return view(*args, **kwargs)
    return wrapped


# BAGIAN | Proteksi fitur khusus Admin
def admin_required(view):
    @login_required
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user.role != "admin":
            if request.path.startswith("/api/"):
                return error_response("FORBIDDEN", "Akses ini hanya tersedia untuk Admin.", 403)
            from flask import abort
            abort(403)
        return view(*args, **kwargs)
    return wrapped


# BAGIAN | Memuat akun dari sesi dan mengatur header keamanan
def register_security(app):
    @app.before_request
    def load_logged_in_user():
        g.user = None
        # Public assets do not need an account query.
        if request.endpoint == "static":
            return
        user_id = session.get("user_id")
        if user_id is None:
            return
        if type(user_id) is not int or user_id <= 0:
            session.clear()
            return
        g.user = db.session.get(User, user_id)
        if g.user is None:
            session.clear()

    @app.after_request
    def prevent_auth_response_caching(response):
        if request.endpoint != "static":
            response.headers["Cache-Control"] = "no-store"
            response.headers["Pragma"] = "no-cache"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response
