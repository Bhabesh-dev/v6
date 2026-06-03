from sqlalchemy import Column, String, Integer, DateTime
from sqlalchemy.sql import func
from .db import Base

class DatasetRegistry(Base):
    __tablename__ = 'iceberg_datasets'
    dataset_name = Column(String(255), primary_key=True)
    partition_keys = Column(String(500), nullable=True)
    primary_key = Column(String(100), default='row_id', nullable=False)

class DraftEdit(Base):
    __tablename__ = 'draft_edits'
    request_id = Column(String(36), primary_key=True)
    dataset_name = Column(String(255), index=True, nullable=False)
    row_id = Column(String(255), nullable=False)
    status = Column(String(50), nullable=False)
    changes = Column(String, nullable=False)

class AuditLog(Base):
    __tablename__ = 'audit_log'
    audit_id = Column(Integer, primary_key=True, autoincrement=True)
    dataset_name = Column(String(255), index=True, nullable=False)
    row_id = Column(String(255), nullable=False)
    changes = Column(String, nullable=False)
    approved_at = Column(DateTime, default=func.now())