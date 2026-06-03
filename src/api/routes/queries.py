from flask import Blueprint, request
from src.api.envelope import success_response, error_response
from src.services.query_service import QueryService

query_bp = Blueprint('queries', __name__)

@query_bp.route('/api/v1/data/<table_name>', methods=['GET'])
def get_paginated_data(table_name):
    try: return success_response(QueryService.get_paginated_lake_records(table_name, int(request.args.get('page', 1)), int(request.args.get('size', 50))))
    except Exception as e: return error_response("LAKE_QUERY_FAILED", str(e), 500)

@query_bp.route('/api/v1/data/<table_name>/drafts', methods=['GET'])
def get_drafts(table_name):
    try: return success_response(QueryService.get_staged_draft_mutations(table_name))
    except Exception as e: return error_response("DRAFT_QUERY_FAILED", str(e), 500)

@query_bp.route('/api/v1/data/<table_name>/audit', methods=['GET'])
def get_audit_log(table_name):
    try: return success_response(QueryService.get_dataset_audit_trail(table_name))
    except Exception as e: return error_response("AUDIT_TRAIL_FAILED", str(e), 500)

# NEW: Expose the CSV download endpoint
@query_bp.route('/api/v1/data/<table_name>/export', methods=['GET'])
def export_csv(table_name):
    try: return success_response({"csv_content": QueryService.export_lake_to_csv(table_name)})
    except Exception as e: return error_response("EXPORT_FAILED", str(e), 500)