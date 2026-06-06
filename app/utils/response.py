from flask import jsonify


def success_response(data=None, message="OK", meta=None, status_code=200):
    body = {"success": True, "message": message}
    if data is not None:
        body["data"] = data
    if meta is not None:
        body["meta"] = meta
    return jsonify(body), status_code


def error_response(message, status_code=400):
    return jsonify({"success": False, "error": message}), status_code
