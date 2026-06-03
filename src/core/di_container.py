import os
from contextlib import contextmanager
from pyiceberg.catalog import load_catalog
from dotenv import load_dotenv
from src.core.db import get_session

load_dotenv()
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '../../'))

class DIContainer:
    @staticmethod
    def get_iceberg():
        # SQLAlchemy handles absolute Windows paths perfectly
        cat_path = os.path.join(BASE_DIR, 'lake_catalog.db').replace('\\', '/')
        def_cat = f"sqlite:///{cat_path}"
        
        # FIX: The PyArrow Windows Drive-Letter Bypass
        # A relative path prevents PyIceberg from reading 'D:' as a protocol scheme
        def_wh = "./warehouse"
        
        catalog_uri = os.getenv("CATALOG_URI", def_cat)
        warehouse_path = os.getenv("WAREHOUSE_PATH", def_wh)
        
        return load_catalog("default", **{"uri": catalog_uri, "warehouse": warehouse_path})

    @staticmethod
    @contextmanager
    def get_db():
        session = get_session()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()