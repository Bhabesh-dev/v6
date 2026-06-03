import json
import uuid
import threading
import io
import pandas as pd
import pyarrow as pa
from src.core.di_container import DIContainer
from src.core.models import DraftEdit, AuditLog, DatasetRegistry

class CommandService:
    @staticmethod
    def submit_draft_edit(table_name: str, row_id: str, status: str, change_payload: dict) -> str:
        req_id = str(uuid.uuid4())
        with DIContainer.get_db() as session:
            session.add(DraftEdit(request_id=req_id, dataset_name=table_name, row_id=str(row_id), status=status, changes=json.dumps(change_payload)))
        return req_id

    @staticmethod
    def submit_bulk_draft_edits(table_name: str, rows: list, status: str) -> int:
        drafts_to_insert = [DraftEdit(request_id=str(uuid.uuid4()), dataset_name=table_name, row_id=str(row.pop("row_id")), status=status, changes=json.dumps(row)) for row in rows if "row_id" in row]
        with DIContainer.get_db() as session:
            session.bulk_save_objects(drafts_to_insert)
        return len(drafts_to_insert)

    # 🚀 NEW: True Asynchronous File Processor
    @staticmethod
    def stage_file_async(table_name: str, file_bytes: bytes, filename: str, mode: str):
        def worker():
            try:
                # 1. Parse File
                df = pd.read_csv(io.BytesIO(file_bytes), dtype=str) if filename.endswith('.csv') else pd.read_excel(io.BytesIO(file_bytes), dtype=str)
                df = df.dropna(how='all').fillna("")
                
                drafts_to_insert = []
                
                # 2. Stage the "Full Overwrite" Command Proxy for the Data Steward
                if mode == 'full':
                    drafts_to_insert.append(DraftEdit(
                        request_id=str(uuid.uuid4()), dataset_name=table_name, row_id="__SYS_FULL_OVERWRITE__", status="DRAFT",
                        changes=json.dumps({"_instruction": "APPROVING THIS WILL WIPE THE EXISTING TABLE AND REPLACE IT."})
                    ))

                # 3. Stage the actual row deltas
                for _, row in df.iterrows():
                    row_dict = row.to_dict()
                    if "row_id" in row_dict and str(row_dict["row_id"]).strip() != "":
                        drafts_to_insert.append(DraftEdit(
                            request_id=str(uuid.uuid4()), dataset_name=table_name, row_id=str(row_dict["row_id"]), status="DRAFT", changes=json.dumps(row_dict)
                        ))
                        
                with DIContainer.get_db() as session:
                    session.bulk_save_objects(drafts_to_insert)
                print(f"✅ Async Staging Complete: {len(drafts_to_insert)} drafts queued for {table_name}.")
            except Exception as e:
                print(f"❌ Async File Processing Error: {e}")

        # Spawn non-blocking background thread
        threading.Thread(target=worker).start()

    @staticmethod
    def transition_draft_status(request_id: str, target_status: str) -> bool:
        with DIContainer.get_db() as session:
            draft = session.query(DraftEdit).filter_by(request_id=request_id).first()
            if draft:
                draft.status = target_status
                return True
            return False

    @staticmethod
    def purge_draft(request_id: str) -> bool:
        with DIContainer.get_db() as session:
            return session.query(DraftEdit).filter_by(request_id=request_id).delete() > 0

    @staticmethod
    def merge_drafts_to_lake(table_name: str, row_ids: list) -> None:
        with DIContainer.get_db() as session:
            registry = session.query(DatasetRegistry).filter_by(dataset_name=table_name).first()
            pk_col = registry.primary_key if registry else "row_id"
            
            drafts = session.query(DraftEdit).filter(DraftEdit.dataset_name == table_name, DraftEdit.row_id.in_(row_ids)).all()
            if not drafts: raise ValueError("Target drafts missing.")

            table = DIContainer.get_iceberg().load_table(f"default.{table_name}")
            target_schema = table.schema().as_arrow()
            current_df = table.scan().to_arrow().to_pandas()
            current_df.set_index(pk_col, inplace=True)
            original_dtypes = current_df.dtypes
            
            # 🚀 NEW: Detect Full Overwrite Command
            if any(d.row_id == "__SYS_FULL_OVERWRITE__" for d in drafts):
                current_df = current_df.iloc[0:0] # Safely clear dataframe contents while preserving schema
            
            for draft in drafts:
                if draft.row_id == "__SYS_FULL_OVERWRITE__":
                    session.delete(draft)
                    continue
                    
                changes = json.loads(draft.changes)
                idx_val = int(draft.row_id) if pd.api.types.is_numeric_dtype(current_df.index) else str(draft.row_id)
                
                # Upsert Logic
                if idx_val in current_df.index:
                    for col, val in changes.items():
                        if col in current_df.columns: 
                            if original_dtypes[col] == 'bool' and isinstance(val, str):
                                val = val.strip().lower() in ['true', '1', 't', 'y', 'yes']
                            current_df.at[idx_val, col] = val
                else:
                    new_row = pd.Series(changes, name=idx_val)
                    current_df = pd.concat([current_df, new_row.to_frame().T])
                
                session.add(AuditLog(dataset_name=table_name, row_id=draft.row_id, changes=draft.changes))
                session.delete(draft)
                
            current_df.reset_index(inplace=True)
            for col in current_df.columns:
                if col in original_dtypes: current_df[col] = current_df[col].astype(original_dtypes[col])
                    
            table.overwrite(pa.Table.from_pandas(current_df, schema=target_schema))