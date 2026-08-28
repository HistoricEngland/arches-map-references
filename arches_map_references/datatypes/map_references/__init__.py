# This package contains specific grid reference implementations.
# AVAILABLE_GRID_REFERENCES is defined in map_reference.py to avoid circular imports.
#
# Handler registry: maps grid_reference_name -> handler class.
# Each handler module self-registers by appending to this dict at module level.
# MapReferenceDataType auto-discovers handlers via pkgutil on first use.
MAP_REFERENCE_HANDLERS = {}