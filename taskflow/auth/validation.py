# FILE | Validasi input registrasi dan login

from email_validator import EmailNotValidError, validate_email


# BAGIAN | Pemeriksaan tipe dan normalisasi field
def _string_field(payload, key, label, errors, *, strip=True):
    value = payload.get(key)
    if not isinstance(value, str):
        errors[key] = f"{label} wajib diisi dengan teks."
        return ""
    value = value.strip() if strip else value
    if not value:
        errors[key] = f"{label} wajib diisi."
    return value


def _email_field(payload, errors):
    email = _string_field(payload, "email", "Email", errors).lower()
    if not email:
        return email
    if len(email) > 254:
        errors["email"] = "Email maksimal 254 karakter."
        return email
    try:
        # Validate syntax only; registration does not depend on external DNS.
        return validate_email(email, check_deliverability=False).normalized.lower()
    except EmailNotValidError:
        errors["email"] = "Masukkan alamat email yang valid."
        return email


def _unknown_fields(payload, allowed, errors):
    for key in payload.keys() - allowed:
        errors[key] = "Field ini tidak diperbolehkan."


# BAGIAN | Validasi registrasi
def validate_registration(payload):
    errors = {}
    _unknown_fields(payload, {"full_name", "email", "password", "confirm_password"}, errors)
    name = _string_field(payload, "full_name", "Nama lengkap", errors)
    email = _email_field(payload, errors)
    password = _string_field(payload, "password", "Password", errors, strip=False)
    confirmation = _string_field(payload, "confirm_password", "Konfirmasi password", errors, strip=False)

    if len(name) > 100:
        errors["full_name"] = "Nama lengkap maksimal 100 karakter."
    if password and len(password) < 8:
        errors["password"] = "Password minimal 8 karakter."
    if confirmation and password != confirmation:
        errors["confirm_password"] = "Konfirmasi password tidak sesuai."

    return {"full_name": name, "email": email, "password": password}, errors


# BAGIAN | Validasi login
def validate_login(payload):
    errors = {}
    _unknown_fields(payload, {"email", "password"}, errors)
    email = _email_field(payload, errors)
    password = _string_field(payload, "password", "Password", errors, strip=False)
    return {"email": email, "password": password}, errors
