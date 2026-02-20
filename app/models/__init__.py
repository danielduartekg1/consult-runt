"""
Modelos Pydantic para la API
"""

from .process_models import (
    RuntProcessRecord,
    RuntProcess,
    ComparendoProcessRecord,
    ComparendoProcess,
    ProcessStatus,
    ProcessType
)
from .record_models import (
    RuntRecordInput,
    ComparendoRecordInput
)
from .request_models import (
    UploadRuntProcessRequest,
    UploadComparendoProcessRequest,
    ProcessResponse,
    RecordResponse
)
from .user_models import (
    User,
    UserCreate,
    UserUpdate,
    UserResponse,
    UserRole,
    LoginRequest,
    LoginResponse,
    TokenData
)

__all__ = [
    'RuntProcessRecord',
    'RuntProcess',
    'ComparendoProcessRecord',
    'ComparendoProcess',
    'ProcessStatus',
    'ProcessType',
    'RuntRecordInput',
    'ComparendoRecordInput',
    'UploadRuntProcessRequest',
    'UploadComparendoProcessRequest',
    'ProcessResponse',
    'RecordResponse',
    'User',
    'UserCreate',
    'UserUpdate',
    'UserResponse',
    'UserRole',
    'LoginRequest',
    'LoginResponse',
    'TokenData'
]
