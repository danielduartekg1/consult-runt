"""
Repositorios para acceso a datos (Firestore)
"""

from .process_repository import ProcessRepository
from .record_repository import RecordRepository
from .user_repository import UserRepository

__all__ = ['ProcessRepository', 'RecordRepository', 'UserRepository']
