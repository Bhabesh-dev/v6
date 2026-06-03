import pyarrow as pa
from src.core.di_container import DIContainer
from src.core.models import DatasetRegistry

class RegistryService:
    @staticmethod
    def get_all_datasets() -> dict:
        with DIContainer.get_db() as session:
            datasets_db = session.query(DatasetRegistry).all()
            return {
                d.dataset_name: {
                    "partitions": [k.strip() for k in d.partition_keys.split(',')] if d.partition_keys else [],
                    "primary_key": d.primary_key
                } for d in datasets_db
            }

    @staticmethod
    def provision_dataset(name: str, partitions: list, primary_key: str) -> None:
        table_name = name.strip().replace(" ", "_").lower()
        pk = primary_key.strip().lower()
        
        base_schema = pa.schema([
            ("row_id", pa.string()), ("tenant_id", pa.int32()), ("region", pa.string()), 
            ("status", pa.string()), ("priority", pa.string()), ("flag_is_active", pa.bool_())
        ])
        
        iceberg = DIContainer.get_iceberg()
        try: iceberg.create_namespace("default")
        except: pass 
            
        try: iceberg.create_table(f"default.{table_name}", schema=base_schema)
        except Exception as e:
            if "already exists" not in str(e).lower(): raise e
                
        with DIContainer.get_db() as session:
            dataset = session.query(DatasetRegistry).filter_by(dataset_name=table_name).first()
            if not dataset:
                dataset = DatasetRegistry(dataset_name=table_name)
                session.add(dataset)
            dataset.partition_keys = ",".join(partitions)
            dataset.primary_key = pk