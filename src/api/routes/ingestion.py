from flask import Blueprint, request
from src.api.envelope import success_response, error_response
from src.services.ingestion_service import IngestionService

ingestion_bp = Blueprint('ingestion', __name__)

@ingestion_bp.route('/api/v1/data/<table_name>/bulk-upload', methods=['POST'])
def bulk_upload_excel(table_name):
    if 'file' not in request.files: return error_response("MISSING_FILE", "File is required.", 400)
    try:
        IngestionService.execute_bulk_excel_merge(table_name, request.files['file'], request.form.get('mode', 'delta').lower())
        return success_response({"message": "Bulk file merged."})
    except Exception as e: return error_response("BULK_MERGE_FAILED", str(e), 500)

@ingestion_bp.route('/api/v1/data/<table_name>/ingest', methods=['POST'])
def trigger_ingestion(table_name):
    payload = request.json
    try:
        IngestionService.execute_async_parquet_ingestion(
            table_name,
            payload.get("file_key", ""),
            payload.get("mode", "delta"),
            payload.get("chunk_strategy", "partition"),
            payload.get("chunk_size", 10000),
            payload.get("partition_keys", [])
        )
        return success_response({"message": "Async Parquet worker successfully started."}, 202)
    except Exception as e:
        return error_response("INGESTION_TRIGGER_FAILED", str(e), 500)