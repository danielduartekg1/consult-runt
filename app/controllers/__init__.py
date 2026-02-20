"""
Controladores para los endpoints de la API
"""

from .consulta_controller import router as consulta_router
from .process_controller import router as process_router
from .batch_controller import router as batch_router
from .auth_controller import router as auth_router
from .user_controller import router as user_router
from .runt_records_controller import router as runt_records_router
from .comparendo_records_controller import router as comparendo_records_router
from .zoho_config_controller import router as zoho_config_router
from .zoho_sync_controller import router as zoho_sync_router

__all__ = [
    'consulta_router', 'process_router', 'batch_router', 'auth_router', 'user_router',
    'runt_records_router', 'comparendo_records_router', 'zoho_config_router', 'zoho_sync_router'
]

