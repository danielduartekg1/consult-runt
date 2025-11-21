"""
Scrapers para diferentes portales de movilidad
"""

from .medellin import PortalMovilidadScraper
from .barranquilla import PortalBarranquillaScraper
from .itagui import PortalItaguiScraper
from .envigado import PortalEnvigadoScraper
from .simit import PortalSimitScraper

__all__ = [
    'PortalMovilidadScraper',
    'PortalBarranquillaScraper',
    'PortalItaguiScraper',
    'PortalEnvigadoScraper',
    'PortalSimitScraper',
]

