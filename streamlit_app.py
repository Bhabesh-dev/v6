import streamlit as st
import requests
import pandas as pd
import os
from dotenv import load_dotenv

st.set_page_config(page_title="Enterprise Data Lake", layout="wide")
load_dotenv()
API_HOST = os.getenv("API_URL", "http://127.0.0.1:5000")

def call_api(endpoint, method="GET", **kwargs):
    try:
        res = requests.request(method, f"{API_HOST}{endpoint}", **kwargs)
        if res.status_code in [200, 201, 202]:
            payload = res.json()
            if isinstance(payload, list): return payload
            if isinstance(payload, dict):
                data = payload.get("data", payload)
                if isinstance(data, list) and len(data) == 1 and isinstance(data[0], dict) and ("records" in data[0].keys() or any(isinstance(v, dict) for v in data[0].values())): return data[0]
                return data
            return payload
        st.error(f"API Error {res.status_code} at {endpoint}")
        return None
    except Exception as e:
        st.error(f"Connection Failed to {endpoint}: {str(e)}")
        return None

# ==========================================
# 🗂️ LEFT NAVIGATION: CATALOG & INGESTION
# ==========================================
st.sidebar.title("🗄️ Data Catalog")
DATASETS = {}
registry_data = call_api("/api/v1/datasets")
if registry_data and isinstance(registry_data, dict):
    for k, v in registry_data.items(): DATASETS[k] = v if isinstance(v, dict) else {"partitions": [], "primary_key": "row_id"}

with st.sidebar.expander("➕ Create New Dataset", expanded=False):
    with st.form("new_dataset_form"):
        new_name = st.text_input("Dataset Name")
        new_pk = st.text_input("Primary Key", value="row_id")
        if st.form_submit_button("Create Table", type="primary") and new_name:
            if call_api("/api/v1/datasets", method="POST", json={"name": new_name, "partitions": [], "primary_key": new_pk.strip().lower()}): st.rerun()

st.sidebar.divider()
dataset_options = list(DATASETS.keys())
if not dataset_options:
    st.warning("No datasets found. Run seed_lake.py")
    st.stop()

selected_dataset = st.sidebar.radio("Select Active Dataset:", dataset_options)
dataset_config = DATASETS.get(selected_dataset, {"partitions": [], "primary_key": "row_id"})
PK_COL = dataset_config.get("primary_key", "row_id")
API_BASE = f"/api/v1/data/{selected_dataset}"

# ==========================================
# 📥 S3 ASYNC PARQUET INGESTION 
# ==========================================
st.sidebar.divider()
st.sidebar.subheader("📥 Async Parquet Ingestion")
with st.sidebar.form("ingestion_form"):
    st.caption("Direct Lake Load (No steward approval required)")
    file_path = st.text_input("S3/Local Path:", value=f"s3://raw-zone/{selected_dataset}.parquet")
    ingest_mode = st.radio("Upload Mode:", ["Delta (Upsert)", "Full (Overwrite)"])
    chunk_strat = st.selectbox("Chunking Strategy:", ["Partition Keys", "Row Count"])
    
    user_partition_keys = st.text_input("Partition Keys (Comma separated):", value=", ".join(dataset_config.get("partitions", [])))
    chunk_size = st.number_input("Rows per split (If Row Count):", min_value=1000, max_value=500000, value=10000, step=5000)
    
    if st.form_submit_button("Trigger Background Worker", type="primary"):
        payload = {
            "file_key": file_path, 
            "mode": "delta" if "Delta" in ingest_mode else "full",
            "chunk_strategy": "partition" if "Partition" in chunk_strat else "row_count",
            "chunk_size": chunk_size,
            "partition_keys": [k.strip() for k in user_partition_keys.split(",") if k.strip()]
        }
        if call_api(f"{API_BASE}/ingest", method="POST", json=payload):
            st.sidebar.success(f"✅ Background job queued successfully.")

# ==========================================
# 📊 UI LAYOUT: TABS & ACTION TOOLBAR
# ==========================================
st.title(f"🧊 {selected_dataset.replace('_', ' ').title()}")

raw_drafts = call_api(f"{API_BASE}/drafts")
all_drafts = [raw_drafts] if isinstance(raw_drafts, dict) else (raw_drafts if isinstance(raw_drafts, list) else [])
saved_drafts = [d for d in all_drafts if isinstance(d, dict) and d.get('status') in ['DRAFT', 'PENDING_APPROVAL']] 
submitted_drafts = [d for d in all_drafts if isinstance(d, dict) and d.get('status') == 'SUBMITTED']

tab1, tab2, tab3, tab4 = st.tabs(["✍️ Working Grid", f"📁 My Drafts ({len(saved_drafts)})", f"⏳ Approvals ({len(submitted_drafts)})", "📜 Audit Trail"])

with tab1:
    # --- TOP ACTION BAR FOR EXPORT/IMPORT ---
    st.markdown("### 🛠️ Bulk CSV/Excel Operations")
    col_dl, col_ul = st.columns(2)
    
    with col_dl:
        st.info("⬇️ **Extract from Data Lake**")
        if st.button("Generate CSV Export", use_container_width=True):
            with st.spinner("Compiling Iceberg Snapshot..."):
                export_res = call_api(f"{API_BASE}/export")
                if export_res and "csv_content" in export_res:
                    st.session_state["csv_export"] = export_res["csv_content"]
        
        if "csv_export" in st.session_state:
            st.download_button(label="Download Generated CSV", data=st.session_state["csv_export"], file_name=f"{selected_dataset}.csv", mime="text/csv", type="primary", use_container_width=True)

    with col_ul:
        st.info("📤 **Upload CSV to Approval Queue**")
        with st.form("csv_upload_form"):
            uploaded_file = st.file_uploader("Upload Modified File", type=["csv", "xlsx"], label_visibility="collapsed")
            upload_mode = st.radio("Upload Mode:", ["Delta (Upsert)", "Full (Overwrite)"], horizontal=True)
            
            if st.form_submit_button("Transmit to Backend", type="primary", use_container_width=True):
                if uploaded_file:
                    mode_val = "delta" if "Delta" in upload_mode else "full"
                    files = {"file": (uploaded_file.name, uploaded_file.getvalue(), "application/octet-stream")}
                    
                    with st.spinner("Transmitting binary payload over HTTP..."):
                        call_api(f"{API_BASE}/draft-edit/file", method="POST", files=files, data={"mode": mode_val})
                    
                    st.success("✅ File securely transmitted! Refresh in a few seconds to see drafts.")
                    st.session_state.pop("csv_export", None) 
                else:
                    st.warning("Please attach a file.")

    st.divider()
    
    # --- LIVE DATA GRID ---
    st.markdown("### ✍️ Live Data Grid")
    col_p1, col_p2, col_p3 = st.columns([2, 2, 8])
    with col_p1: page_size = st.selectbox("Rows per page:", [50, 100, 500])
    with col_p2: current_page = st.number_input("Page:", min_value=1, value=1)
    
    raw_payload = call_api(f"{API_BASE}?page={current_page}&size={page_size}")
    grid_payload = raw_payload if isinstance(raw_payload, dict) else (raw_payload[0] if isinstance(raw_payload, list) and len(raw_payload) > 0 and isinstance(raw_payload[0], dict) and "records" in raw_payload[0] else {"records": raw_payload if isinstance(raw_payload, list) else [], "meta": {}})
    
    records, meta = grid_payload.get("records", []), grid_payload.get("meta", {})
    with col_p3: st.caption(f"Page **{meta.get('current_page', 1)}** of **{meta.get('total_pages', 1)}** (Total: {meta.get('total_records', 0):,})")
    
    if records:
        df_grid = pd.DataFrame(records)
        changes = st.session_state.get("grid_editor", {}).get("edited_rows", {})
        if changes and st.button("💾 Save Grid Edits to Drafts", type="primary"):
            for row_idx, edits in changes.items():
                payload = {"row_id": str(df_grid.iloc[row_idx][PK_COL]), "status": "DRAFT"}
                payload.update(edits) 
                call_api(f"{API_BASE}/draft-edit", method="POST", json=payload)
            st.rerun()
        st.data_editor(df_grid, use_container_width=True, height=500, key="grid_editor", disabled=[PK_COL])
    else: st.info("No records found.")

with tab2:
    if saved_drafts:
        df_display = pd.concat([pd.DataFrame(saved_drafts).drop(columns=['changes']), pd.DataFrame(saved_drafts)['changes'].apply(pd.Series).add_prefix('NEW_')], axis=1)
        df_display.insert(0, "Select", False)
        
        if "row_id" in df_display.columns and "__SYS_FULL_OVERWRITE__" in df_display["row_id"].values:
            st.warning("⚠️ Notice: A 'Full Overwrite' command has been staged. Submitting it will prompt the Data Steward to wipe the table.")
            
        if st.button("📤 Submit Selected to Data Stewards", type="primary"):
            for idx, state in st.session_state.get('draft_grid', {}).get('edited_rows', {}).items():
                if state.get("Select"): call_api(f"{API_BASE}/drafts/{df_display.iloc[idx]['request_id']}/status", method="PATCH", json={"status": "SUBMITTED"})
            st.rerun()
        st.data_editor(df_display, hide_index=True, key="draft_grid", use_container_width=True)
    else: st.info("No unsubmitted drafts.")

with tab3:
    if submitted_drafts:
        df_display_sub = pd.concat([pd.DataFrame(submitted_drafts).drop(columns=['changes']), pd.DataFrame(submitted_drafts)['changes'].apply(pd.Series).add_prefix('REQ_')], axis=1)
        df_display_sub.insert(0, "Select", False)
        
        # 🚀 WARNING FOR STEWARDS
        if "row_id" in df_display_sub.columns and "__SYS_FULL_OVERWRITE__" in df_display_sub["row_id"].values:
            st.error("🚨 DANGER: This batch contains a FULL OVERWRITE command. Approving it will drop all existing table data and replace it entirely.")
            
        if st.button("✅ Approve Selected & Merge to Iceberg", type="primary"):
            ids_to_approve = [df_display_sub.iloc[idx]['row_id'] for idx, state in st.session_state.get('app_grid', {}).get('edited_rows', {}).items() if state.get("Select")]
            if ids_to_approve:
                call_api("/api/v1/data/approve", method="POST", json={"table_name": selected_dataset, "row_ids": ids_to_approve})
                st.rerun()
        st.data_editor(df_display_sub, hide_index=True, key="app_grid", use_container_width=True)
    else: st.info("No pending approvals awaiting Data Steward review.")

with tab4:
    raw_audit = call_api(f"{API_BASE}/audit")
    audit_data = [raw_audit] if isinstance(raw_audit, dict) else (raw_audit if isinstance(raw_audit, list) else [])
    if audit_data:
        st.dataframe(pd.concat([pd.DataFrame(audit_data).drop(columns=['changes']), pd.DataFrame(audit_data)['changes'].apply(pd.Series).add_prefix('UPDATED_')], axis=1), use_container_width=True, hide_index=True)
    else: st.info("No approval history found for this dataset.")