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


BASIC_GRID_REFERENCE_OPTION = {
    "id": "basic_map_reference",
    "text": "Basic map reference",
}

BNG_GRID_REFERENCE_OPTION = {
    "id": "bng_map_reference",
    "text": "BNG map reference",
}

def get_available_grid_references():
    """Dynamically discover GRID_REFERENCE_OPTION from sibling datatype modules.

    This scans source files instead of importing modules to avoid circular imports
    during datatype registration/update.
    """
    options = [BASIC_GRID_REFERENCE_OPTION]
    option_ids = {BASIC_GRID_REFERENCE_OPTION["id"]}
    map_references_dir = os.path.join(os.path.dirname(__file__), "map_references")

    if not os.path.isdir(map_references_dir):
        return options

    for filename in sorted(os.listdir(map_references_dir)):
        if not filename.endswith(".py") or filename == "__init__.py":
            continue

        filepath = os.path.join(map_references_dir, filename)
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                module_ast = ast.parse(f.read(), filename=filename)
        except Exception:
            continue

        discovered_option = None
        for node in module_ast.body:
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name) and target.id == "GRID_REFERENCE_OPTION":
                        try:
                            discovered_option = ast.literal_eval(node.value)
                        except Exception:
                            discovered_option = None
                        break
            if discovered_option is not None:
                break

        if (
            isinstance(discovered_option, dict)
            and discovered_option.get("id")
            and discovered_option.get("id") not in option_ids
        ):
            options.append(discovered_option)
            option_ids.add(discovered_option["id"])

    return options


AVAILABLE_GRID_REFERENCES = get_available_grid_references()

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

    def validate(self, value, *args, **kwargs):
        return super(MapReferenceDataType, self).validate(value, *args, **kwargs)
    
    def convert_to_latlong(self, value):
        raise NotImplementedError
    
    def append_to_document(self, document, nodevalue, nodeid, tile, provisional=False):
        super(MapReferenceDataType, self).append_to_document(
            document, nodevalue, nodeid, tile, provisional
        )


