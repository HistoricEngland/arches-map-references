from arches.app.datatypes.base import BaseDataType
from arches.app.datatypes.core.non_localized_string import NonLocalizedStringDataType
from arches.app.models.models import Widget
from arches.app.models.system_settings import settings
from arches.app.search.elasticsearch_dsl_builder import Match, Exists
from arches.app.search.search_term import SearchTerm
from django.contrib.gis.geos import GEOSGeometry
import ast
import logging
import os


AVAILABLE_GRID_REFERENCES = settings.GRID_REFERENCE_OPTIONS

map_reference_widget = Widget.objects.get(name="basic-map-reference")

details = {
    "datatype": "map-reference",
    "iconclass": "fa fa-location-arrow",
    "modulename": "map_reference.py",
    "classname": "MapReferenceDataType",
    "defaultwidget": map_reference_widget,
    "defaultconfig": {
        "grid_reference_name": None,
        "available_grid_references": AVAILABLE_GRID_REFERENCES,
    },
    "configcomponent": "views/components/datatypes/map-reference",
    "configname": "map-reference-datatype-config",
    "isgeometric": False,
    "issearchable": True,
}


class MapReferenceDataType(NonLocalizedStringDataType):

    def __init__(self, *args, **kwargs):
        super(MapReferenceDataType, self).__init__(*args, **kwargs)
        self.details = details

    def _get_grid_reference_name_from_node(self, node):
        """Return the grid_reference_name from a node's config, or None."""
        if node is None:
            return None
        config = getattr(node, 'config', None) or {}
        if hasattr(config, 'get'):
            return config.get('grid_reference_name')
        return None

    def _get_grid_reference_name_from_nodeid(self, nodeid):
        """Return the grid_reference_name for a node looked up by ID."""
        from arches.app.models.models import Node
        try:
            node = Node.objects.get(nodeid=nodeid)
            return self._get_grid_reference_name_from_node(node)
        except Node.DoesNotExist:
            return None

    def _get_handler_for_grid_reference(self, grid_reference_name):
        """Return a handler instance for the given grid_reference_name, or None.

        Handlers are discovered automatically from the map_references package.
        To add a new map reference type, create a module in
        arches_map_references/datatypes/map_references/ and self-register by adding:

            from arches_map_references.datatypes.map_references import MAP_REFERENCE_HANDLERS
            MAP_REFERENCE_HANDLERS['my_grid_reference_name'] = MyHandlerClass

        at the bottom of that module.  No changes to this file are required.
        """
        if not grid_reference_name:
            return None

        import pkgutil
        import importlib
        import arches_map_references.datatypes.map_references as handlers_pkg
        from arches_map_references.datatypes.map_references import MAP_REFERENCE_HANDLERS

        if not MAP_REFERENCE_HANDLERS:
            # Trigger self-registration by importing every module in the package.
            for _, modname, _ in pkgutil.iter_modules(handlers_pkg.__path__):
                importlib.import_module(
                    f"arches_map_references.datatypes.map_references.{modname}"
                )

        cls = MAP_REFERENCE_HANDLERS.get(grid_reference_name)
        return cls.__new__(cls) if cls else None

    def get_widget_id_for_grid_reference(self, grid_reference_name):
        """
        Get the widget ID for a given grid reference name.
        
        Maps from grid_reference_name (e.g., 'basic_map_reference', 'bng_map_reference')
        to the corresponding widget ID in the database.
        
        Args:
            grid_reference_name: The grid reference identifier
        
        Returns:
            The widget ID string for the corresponding widget, or default widget ID if not found
        """
        if not grid_reference_name:
            return map_reference_widget.id
        
        # Normalize the grid_reference_name
        normalized_name = (grid_reference_name or '').strip().lower()
        
        # Find the matching grid reference option
        grid_refs = AVAILABLE_GRID_REFERENCES or []
        matching_option = None
        for option in grid_refs:
            if (option.get('id') or '').strip().lower() == normalized_name:
                matching_option = option
                break
        
        if not matching_option:
            return map_reference_widget.id
        
        # Convert option id to widget name (basic_map_reference -> basic-map-reference)
        widget_name = normalized_name.replace('_', '-')
        
        try:
            widget = Widget.objects.get(name=widget_name)
            return widget.id
        except Widget.DoesNotExist:
            return map_reference_widget.id

    def validate(self, value, *args, **kwargs):
        # Base string validation first.
        errors = super(MapReferenceDataType, self).validate(value, *args, **kwargs)

        if value is None or errors:
            return errors

        node = kwargs.get('node')
        grid_reference_name = self._get_grid_reference_name_from_node(node)

        handler = self._get_handler_for_grid_reference(grid_reference_name)
        if handler is not None:
            row_number = kwargs.get('row_number')
            source = kwargs.get('source')
            errors.extend(handler.validate_grid_reference_value(value, row_number=row_number, source=source))

        return errors

    def convert_to_latlong(self, value):
        raise NotImplementedError

    def append_to_document(self, document, nodevalue, nodeid, tile, provisional=False):
        grid_reference_name = self._get_grid_reference_name_from_nodeid(nodeid)

        handler = self._get_handler_for_grid_reference(grid_reference_name)
        if handler is not None and nodevalue is not None:
            return handler.append_to_document(document, nodevalue, nodeid, tile, provisional)

        super(MapReferenceDataType, self).append_to_document(
            document, nodevalue, nodeid, tile, provisional
        )


