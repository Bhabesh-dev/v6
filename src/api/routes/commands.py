import traceback
from flask import Blueprint, request
from src.api.envelope import success_response, error_response
from src.services.command_service import CommandService

command_bp = Blueprint('commands', __name__)

@command_bp.route('/api/v1/data/<table_name>/draft-edit', methods=['POST'])
def stage_draft(table_name):
    payload = request.json
    row_id, status = payload.pop("row_id", None), payload.pop("status", "DRAFT")
    if not row_id: return error_response("INVALID_IDENTIFIER", "row_id is mandatory.", 400)
    try: return success_response({"message": "Draft staged.", "request_id": CommandService.submit_draft_edit(table_name, row_id, status, payload)}, 201)
    except Exception as e: return error_response("STAGING_FAILED", str(e), 500)

@command_bp.route('/api/v1/data/<table_name>/draft-edit/bulk', methods=['POST'])
def stage_bulk_drafts(table_name):
    payload = request.json
    try: return success_response({"message": f"{CommandService.submit_bulk_draft_edits(table_name, payload.get('rows', []), payload.get('status', 'DRAFT'))} drafts staged."}, 201)
    except Exception as e: return error_response("BULK_STAGING_FAILED", str(e), 500)

# 🚀 NEW: File Upload Endpoint
@command_bp.route('/api/v1/data/<table_name>/draft-edit/file', methods=['POST'])
def stage_file_drafts(table_name):
    if 'file' not in request.files: return error_response("MISSING_FILE", "File required.", 400)
    try:
        file = request.files['file']
        CommandService.stage_file_async(table_name, file.read(), file.filename, request.form.get('mode', 'delta'))
        return success_response({"message": "File received. Processing asynchronously in the background."}, 202)
    except Exception as e:
        return error_response("FILE_STAGING_FAILED", str(e), 500)

@command_bp.route('/api/v1/data/<table_name>/drafts/<request_id>/status', methods=['PATCH'])
def update_draft_status(table_name, request_id):
    try: return success_response({"message": "Updated."}) if CommandService.transition_draft_status(request_id, request.json.get("status", "SUBMITTED")) else error_response("NOT_FOUND", "Draft missing.", 404)
    except Exception as e: return error_response("TRANSITION_FAILED", str(e), 500)

@command_bp.route('/api/v1/data/<table_name>/drafts/<request_id>/reject', methods=['DELETE'])
def reject_draft(table_name, request_id):
    try: return success_response({"message": "Removed."}) if CommandService.purge_draft(request_id) else error_response("NOT_FOUND", "Draft missing.", 404)
    except Exception as e: return error_response("EVICTION_FAILED", str(e), 500)

@command_bp.route('/api/v1/data/approve', methods=['POST'])
def approve_to_iceberg():
    try:
        CommandService.merge_drafts_to_lake(request.json.get("table_name"), request.json.get("row_ids", []))
        return success_response({"message": "Committed to lake."}, 202)
    except Exception as e:
        print("\n--- ICEBERG COMMIT FAILED ---")
        traceback.print_exc()
        return error_response("COMMIT_FAILED", str(e), 500)