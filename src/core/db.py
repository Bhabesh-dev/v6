import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from dotenv import load_dotenv

load_dotenv()
Base = declarative_base()

# Absolute path resolution guarantees OS-agnostic execution
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '../../'))

def get_engine():
    # SQLAlchemy requires forward slashes even on Windows for local files
    db_path = os.path.join(BASE_DIR, 'cqrs_state.db').replace('\\', '/')
    default_uri = f"sqlite:///{db_path}"
    uri = os.getenv("CQRS_DB_URI", default_uri)
    return create_engine(uri, echo=False)

def get_session():
    Session = sessionmaker(bind=get_engine())
    return Session()

def init_db():
    Base.metadata.create_all(get_engine())