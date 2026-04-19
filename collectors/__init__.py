# Collectors package for API data collection
# This module provides various collectors for different API types

from collectors.base import BaseCollector
from collectors.rest_collector import RESTCollector
from collectors.graphql_collector import GraphQLCollector
from collectors.websocket_collector import WebSocketCollector

__all__ = [
    'BaseCollector',
    'RESTCollector',
    'GraphQLCollector',
    'WebSocketCollector',
]

__version__ = '1.0.0'
__author__ = 'ProfessorXAI Team'

# Registry of available collectors
COLLECTOR_REGISTRY = {
    'rest': RESTCollector,
    'graphql': GraphQLCollector,
    'websocket': WebSocketCollector,
}


def get_collector(collector_type, **kwargs):
    # Factory function to get a collector instance by type
    # Args:
    #     collector_type: Type of collector ('rest', 'graphql', 'websocket')
    #     **kwargs: Additional arguments to pass to the collector constructor
    # Returns:
    #     An instance of the requested collector
    # Raises:
    #     ValueError: If collector_type is not recognized
    
    collector_type = collector_type.lower
    
    if collector_type not in COLLECTOR_REGISTRY:
        available = ', '.join(COLLECTOR_REGISTRY.keys)
        raise ValueError(
            f"Unknown collector type: '{collector_type}'. "
            f"Available types: {available}"
        )
    
    collector_class = COLLECTOR_REGISTRY[collector_type]
    return collector_class(**kwargs)


def register_collector(name, collector_class):
    # Register a custom collector class
    # Args:
    #     name: Name to register the collector under
    #     collector_class: The collector class to register
    
    if not issubclass(collector_class, BaseCollector):
        raise TypeError(
            f"Collector class must inherit from BaseCollector, "
            f"got {type(collector_class)}"
        )
    
    COLLECTOR_REGISTRY[name.lower] = collector_class


def list_collectors:
    # List all available collector types
    # Returns:
    #     List of registered collector type names
    
    return list(COLLECTOR_REGISTRY.keys)
