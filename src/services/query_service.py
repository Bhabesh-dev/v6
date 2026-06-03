import json
from src.core.di_container import DIContainer
from src.core.models import DraftEdit, AuditLog

class QueryService:
    @staticmethod
    def get_paginated_lake_records(table_name: str, page: int, size: int) -> dict:
        table = DIContainer.get_iceberg().load_table(f"default.{table_name}")
        arrow_table = table.scan().to_arrow()
        total_records = len(arrow_table)
        
        offset = (page - 1) * size
        sliced_arrow = arrow_table.slice(offset, size)
        data_dict = json.loads(sliced_arrow.to_pandas().to_json(orient='records', date_format='iso'))
        
        return {
            "records": data_dict,
            "meta": { "total_records": total_records, "current_page": page, "page_size": size, "total_pages": (total_records + size - 1) // size if total_records > 0 else 1 }
        }

    @staticmethod
    def get_staged_draft_mutations(table_name: str) -> list:
        with DIContainer.get_db() as session:
            drafts = session.query(DraftEdit).filter_by(dataset_name=table_name).all()
            return [{"request_id": d.request_id, "row_id": d.row_id, "status": d.status, "changes": json.loads(d.changes)} for d in drafts]

    @staticmethod
    def get_dataset_audit_trail(table_name: str) -> list:
        with DIContainer.get_db() as session:
            logs = session.query(AuditLog).filter_by(dataset_name=table_name).order_by(AuditLog.approved_at.desc()).limit(100).all()
            return [{"audit_id": l.audit_id, "row_id": l.row_id, "approved_at": l.approved_at.isoformat(), "changes": json.loads(l.changes)} for l in logs]

    # NEW: Extracts the Data Lake directly to a CSV String
    @staticmethod
    def export_lake_to_csv(table_name: str) -> str:
        table = DIContainer.get_iceberg().load_table(f"default.{table_name}")
        df = table.scan().to_arrow().to_pandas()
        return df.to_csv(index=False)