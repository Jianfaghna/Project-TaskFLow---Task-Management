# FILE | Format permintaan dan respons JSON

from flask import jsonify, request
from werkzeug.exceptions import BadRequest


# BAGIAN | Membaca payload JSON berbentuk objek
def json_object():
    if not request.is_json:
        raise BadRequest()
    try:
        payload = request.get_json()
    except RecursionError as error:
        raise BadRequest() from error
    if not isinstance(payload, dict):
        raise BadRequest()
    return payload


# BAGIAN | Menyusun respons sukses atau error
def success_response(message, data=None, status=200):
    return jsonify(success=True, message=message, data=data), status


def error_response(code, message, status, fields=None):
    error = {"code": code, "message": message}
    if fields:
        error["fields"] = fields
    return jsonify(success=False, error=error), status
