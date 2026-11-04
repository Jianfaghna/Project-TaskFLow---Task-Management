# FILE | Penanganan error untuk API dan halaman HTML

from flask import current_app, g, render_template, request
from flask_wtf.csrf import CSRFError
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.exceptions import HTTPException

from taskflow.extensions import db
from taskflow.responses import error_response


# BAGIAN | Registrasi handler CSRF, database, dan HTTP
def register_error_handlers(app):
    @app.errorhandler(CSRFError)
    def handle_csrf_error(error):
        message = "Token keamanan tidak valid atau kedaluwarsa. Muat ulang halaman dan coba lagi."
        if request.path.startswith("/api/"):
            if g.user is None and (request.blueprint in {"task_api", "attachment_api"} or request.endpoint == "auth_api.logout"):
                return error_response("AUTH_REQUIRED", "Sesi sudah berakhir.", 401)
            return error_response("CSRF_FAILED", message, 403)
        return render_template("error.html", status=403, message=message), 403

    @app.errorhandler(SQLAlchemyError)
    def handle_database_error(error):
        db.session.rollback()
        # Exception text can contain connection details or query parameters.
        current_app.logger.error("Database operation failed (%s).", type(error).__name__)
        return internal_error_response()

    @app.errorhandler(HTTPException)
    def handle_http_error(error):
        messages = {
            400: "Format request tidak valid. Kirim JSON berbentuk object.",
            403: "Anda tidak memiliki izin untuk membuka halaman ini.",
            404: "Halaman yang Anda cari tidak ditemukan.",
            405: "Metode request tidak diperbolehkan.",
            413: "Ukuran request terlalu besar.",
        }
        message = messages.get(error.code, "Permintaan tidak dapat diproses.")
        if error.code == 413 and request.endpoint == "attachment_api.upload_attachment":
            message = "Ukuran lampiran maksimal 5 MB."
        if request.path.startswith("/api/"):
            response, status = error_response(f"HTTP_{error.code}", message, error.code)
            # Preserve protocol headers, for example Allow on HTTP 405.
            for key, value in error.get_headers():
                if key.lower() not in {"content-type", "content-length"}:
                    response.headers[key] = value
            return response, status
        return render_template("error.html", status=error.code, message=message), error.code

    @app.errorhandler(500)
    def handle_internal_error(error):
        return internal_error_response()


# BAGIAN | Respons umum untuk kesalahan internal
def internal_error_response():
    message = "Terjadi kesalahan saat memproses permintaan. Silakan coba lagi nanti."
    if request.path.startswith("/api/"):
        return error_response("INTERNAL_ERROR", message, 500)
    return render_template("error.html", status=500, message=message), 500
