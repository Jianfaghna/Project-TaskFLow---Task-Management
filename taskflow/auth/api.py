# FILE | API registrasi, login, logout, dan akun aktif

from flask import Blueprint, g, session, url_for
from flask_wtf.csrf import generate_csrf
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from taskflow.extensions import db
from taskflow.models import User
from taskflow.responses import error_response, json_object, success_response
from taskflow.auth.permissions import login_required
from taskflow.auth.validation import validate_login, validate_registration

auth_api = Blueprint("auth_api", __name__, url_prefix="/api/auth")


# BAGIAN | Registrasi Member dan pemeriksaan email duplikat
@auth_api.post("/register")
def register():
    values, errors = validate_registration(json_object())
    if errors:
        return error_response("VALIDATION_ERROR", "Periksa kembali data registrasi.", 422, errors)
    if db.session.scalar(select(User).where(User.email == values["email"])) is not None:
        return duplicate_email_response()

    user = User(full_name=values["full_name"], email=values["email"], role="member")
    user.set_password(values["password"])
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError as error:
        db.session.rollback()
        # Handle a concurrent registration that passed the duplicate pre-check.
        if getattr(error.orig, "args", ()) and error.orig.args[0] == 1062:
            return duplicate_email_response()
        raise
    return success_response(
        "Registrasi berhasil. Silakan login.",
        {"user": user.to_public_dict(), "redirect_url": url_for("pages.login", registered=1)},
        201,
    )


def duplicate_email_response():
    return error_response(
        "EMAIL_EXISTS", "Email sudah terdaftar.", 409,
        {"email": "Gunakan email lain atau login dengan akun yang sudah ada."},
    )


# BAGIAN | Login dan pembaruan sesi
@auth_api.post("/login")
def login():
    values, errors = validate_login(json_object())
    if errors:
        return error_response("VALIDATION_ERROR", "Periksa kembali data login.", 422, errors)
    user = db.session.scalar(select(User).where(User.email == values["email"]))
    if user is None or not user.check_password(values["password"]):
        return error_response("INVALID_CREDENTIALS", "Email atau password tidak sesuai.", 401)

    # Discard the anonymous session, including its old CSRF token.
    session.clear()
    session["user_id"] = user.id
    # Flask-WTF caches the token in g for the duration of one request.
    g.pop("csrf_token", None)
    return success_response("Login berhasil.", {
        "user": user.to_public_dict(),
        "csrf_token": generate_csrf(),
        "redirect_url": url_for("pages.dashboard"),
    })


# BAGIAN | Logout dan pembersihan sesi
@auth_api.post("/logout")
@login_required
def logout():
    session.clear()
    return success_response("Logout berhasil.", {"redirect_url": url_for("pages.login")})


# BAGIAN | Informasi akun aktif
@auth_api.get("/me")
@login_required
def me():
    return success_response("Informasi akun aktif.", {
        "user": g.user.to_public_dict(), "csrf_token": generate_csrf(),
    })
