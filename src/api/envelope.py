from flask import jsonify
from datetime import datetime
import uuid

def success_response(data=None, status_code=200):
    return jsonify({"success": True, "data": data, "meta": { "timestamp": datetime.utcnow().isoformat(), "correlation_id": str(uuid.uuid4()) }, "error": None}), status_code

def error_response(code, message, status_code=400):
    return jsonify({"success": False, "data": None, "meta": { "timestamp": datetime.utcnow().isoformat(), "correlation_id": str(uuid.uuid4()) }, "error": { "code": code, "message": message }}), status_code