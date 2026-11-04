# FILE | Validasi, penyimpanan, dan tampilan deskripsi berformat

import json
from itertools import groupby
from urllib.parse import urlsplit

from markupsafe import Markup, escape

DESCRIPTION_LIMIT = 1000
_RICH_PREFIX = "taskflow-rich-v1:"
_RICH_BYTE_LIMIT = 48 * 1024
_INLINE_FORMATS = {"bold", "italic", "link"}
_BLOCK_FORMATS = {"header", "list"}


# BAGIAN | Validasi format dan URL dari editor
def _is_web_link(value):
    if not isinstance(value, str) or len(value) > 2048 or "\\" in value:
        return False
    if any(character.isspace() or ord(character) < 32 or ord(character) == 127 for character in value):
        return False
    try:
        url = urlsplit(value)
        return (url.scheme in {"http", "https"} and bool(url.hostname)
                and url.username is None and url.port != 0)
    except ValueError:
        return False


def _validate_delta(delta):
    if not isinstance(delta, list) or not 1 <= len(delta) <= DESCRIPTION_LIMIT + 1:
        raise ValueError("Format deskripsi tidak valid.")
    for operation in delta:
        if not isinstance(operation, dict) or set(operation) - {"insert", "attributes"}:
            raise ValueError("Format deskripsi tidak valid.")
        value = operation.get("insert")
        attributes = operation.get("attributes", {})
        if not isinstance(value, str) or not value or "\r" in value or not isinstance(attributes, dict):
            raise ValueError("Format deskripsi tidak valid.")
        if attributes.keys() - (_INLINE_FORMATS | _BLOCK_FORMATS):
            raise ValueError("Format deskripsi tidak didukung.")
        if attributes.keys() & _BLOCK_FORMATS:
            valid_header = set(attributes) == {"header"} and type(attributes["header"]) is int and attributes["header"] == 3
            valid_list = set(attributes) == {"list"} and attributes["list"] in ("bullet", "ordered")
            if not (valid_header or valid_list) or value.strip("\n"):
                raise ValueError("Format subjudul atau daftar tidak valid.")
        elif attributes and "\n" in value:
            raise ValueError("Format teks tidak valid.")
        if any(attributes.get(key, True) is not True for key in ("bold", "italic")):
            raise ValueError("Format teks tidak valid.")
        if "link" in attributes and not _is_web_link(attributes["link"]):
            raise ValueError("Gunakan tautan HTTP atau HTTPS yang valid.")

    text = "".join(operation["insert"] for operation in delta)
    if not text.endswith("\n"):
        raise ValueError("Format deskripsi tidak valid.")
    # Delta menyertakan satu baris penutup yang tidak dihitung.
    if len(text) - 1 > DESCRIPTION_LIMIT:
        raise ValueError("Deskripsi maksimal 1.000 karakter.")
    return text[:-1]


# BAGIAN | Simpan data format di kolom deskripsi yang sudah ada
def store_rich_description(delta):
    text = _validate_delta(delta)
    if not text:
        return None
    try:
        if not any(operation.get("attributes") for operation in delta):
            text.encode("utf-8")
            return text
        encoded = json.dumps(delta, ensure_ascii=False, separators=(",", ":"))
        if len(encoded.encode("utf-8")) > _RICH_BYTE_LIMIT:
            raise ValueError("Format deskripsi terlalu besar. Kurangi jumlah atau panjang tautan.")
    except UnicodeEncodeError as error:
        raise ValueError("Deskripsi mengandung karakter yang tidak valid.") from error
    # Data berformat melewati batas teks lama sehingga catatan lama yang
    # kebetulan berawalan penanda ini tetap diperlakukan sebagai teks.
    padding = max(0, DESCRIPTION_LIMIT + 1 - len(_RICH_PREFIX) - len(encoded))
    return _RICH_PREFIX + " " * padding + encoded


def read_description(value):
    if value and len(value) > DESCRIPTION_LIMIT and value.startswith(_RICH_PREFIX):
        try:
            delta = json.loads(value[len(_RICH_PREFIX):])
            return _validate_delta(delta), delta
        except (ValueError, RecursionError):
            pass
    return value, None


# BAGIAN | Hasilkan HTML dari teks yang di-escape dan tag tetap
def render_rich_description(delta):
    lines = []
    parts = []
    for operation in delta:
        attributes = operation.get("attributes", {})
        for index, text in enumerate(operation["insert"].split("\n")):
            if index:
                kind = "h3" if attributes.get("header") else attributes.get("list", "p")
                lines.append((kind, Markup("").join(parts) or Markup("<br>")))
                parts.clear()
            if not text:
                continue
            piece = escape(text)
            if attributes.get("bold"):
                piece = Markup("<strong>{}</strong>").format(piece)
            if attributes.get("italic"):
                piece = Markup("<em>{}</em>").format(piece)
            if "link" in attributes:
                piece = Markup('<a href="{}" rel="noopener noreferrer" target="_blank">{}</a>').format(attributes["link"], piece)
            parts.append(piece)

    rendered = []
    for kind, group in groupby(lines, key=lambda line: line[0]):
        if kind in {"bullet", "ordered"}:
            items = Markup("").join(Markup("<li>{}</li>").format(line) for _, line in group)
            template = Markup("<ul>{}</ul>") if kind == "bullet" else Markup("<ol>{}</ol>")
            rendered.append(template.format(items))
        else:
            template = Markup("<h3>{}</h3>") if kind == "h3" else Markup("<p>{}</p>")
            rendered.extend(template.format(line) for _, line in group)
    return Markup("").join(rendered)
