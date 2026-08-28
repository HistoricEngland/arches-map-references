from arches_map_references.datatypes.map_reference import MapReferenceDataType
from arches.app.models.models import Widget
import json
from datetime import datetime
from django.contrib.gis.geos import GEOSGeometry
import uuid


GRID_REFERENCE_OPTION = {
    "id": "bng_map_reference",
    "text": "BNG map reference",
}

bng_map_reference = Widget.objects.get(name="bng-map-reference")

details = {
    "datatype": "bng-map-reference",
    "iconclass": "fa fa-location-arrow",
    "modulename": "bng_map_reference.py",
    "classname": "BNGMapReferenceDataType",
    "defaultwidget": bng_map_reference,
    "defaultconfig": None,
    "configcomponent": "views/components/datatypes/bng-map-reference",
    "configname": "bng-map-reference-datatype-config",
    "isgeometric": False,
    "issearchable": True,
}


class BNGMapReferenceDataType(MapReferenceDataType):

    grid_square_array = {
            "NA":[0,9],
            "NB":[1,9],
            "NC":[2,9],
            "ND":[3,9],
            "NE":[4,9],
            "OA":[5,9],
            "OB":[6,9],
            "NF":[0,8],
            "NG":[1,8],
            "NH":[2,8],
            "NJ":[3,8],
            "NK":[4,8],
            "OF":[5,8],
            "OG":[6,8],
            "NL":[0,7],
            "NM":[1,7],
            "NN":[2,7],
            "NO":[3,7],
            "NP":[4,7],
            "OL":[5,7],
            "OM":[6,7],
            "NQ":[0,6],
            "NR":[1,6],
            "NS":[2,6],
            "NT":[3,6],
            "NU":[4,6],
            "OQ":[5,6],
            "OR":[6,6],
            "NV":[0,5],
            "NW":[1,5],
            "NX":[2,5],
            "NY":[3,5],
            "NZ":[4,5],
            "OV":[5,5],
            "OW":[6,5],
            "SA":[0,4],
            "SB":[1,4],
            "SC":[2,4],
            "SD":[3,4],
            "SE":[4,4],
            "TA":[5,4],
            "SF":[0,3],
            "SG":[1,3],
            "SH":[2,3],
            "SJ":[3,3],
            "SK":[4,3],
            "TF":[5,3],
            "TG":[6,3],
            "SL":[0,2],
            "SM":[1,2],
            "SN":[2,2],
            "SO":[3,2],
            "SP":[4,2],
            "TL":[5,2],
            "TM":[6,2],
            "SQ":[0,1],
            "SR":[1,1],
            "SS":[2,1],
            "ST":[3,1],
            "SU":[4,1],
            "TQ":[5,1],
            "TR":[6,1],
            "SV":[0,0],
            "SW":[1,0],
            "SX":[2,0],
            "SY":[3,0],
            "SZ":[4,0],
            "TV":[5,0],
            "TW":[6,0]}

    def __init__(self, *args, **kwargs):
        super(BNGMapReferenceDataType, self).__init__(*args, **kwargs)
        self.details = details

    def split_reference_into_parts(self, value):
        
        first_two_characters = value[0:2].upper()
        number_element = value[2:]

        length_of_number_element = len(number_element)
        twelve_figure_value = self.grid_square_array[first_two_characters][0] + number_element[0:length_of_number_element//2] + self.grid_square_array[first_two_characters][1] + number_element[length_of_number_element//2:]

        return first_two_characters, number_element, twelve_figure_value


    def validate_grid_reference_value(self, value, row_number=None, source=None, **kwargs):
        """BNG format checks only — no base-class validation. Call after base validate."""
        errors = []

        if value is None:
            return errors

        try:
            if len(value) != 12:
                errors.append(
                    self.create_error_message(
                        value,
                        source,
                        row_number,
                        "Input data must be exactly 12 characters long.",
                    )
                )
                return errors

            first_two_characters, number_element, _ = self.split_reference_into_parts(value)

            if first_two_characters not in self.grid_square_array.keys():
                errors.append(
                    self.create_error_message(
                        value,
                        source,
                        row_number,
                        "Invalid grid square identifier in input data.",
                    )
                )

            if not number_element.isdigit():
                errors.append(
                    self.create_error_message(
                        value,
                        source,
                        row_number,
                        "Numeric part of the input data is not a valid integer.",
                    )
                )
        except Exception as e:
            errors.append(
                self.create_error_message(
                    value,
                    source,
                    row_number,
                    f"Unexpected error during validation: {str(e)}",
                )
            )

        return errors

    def validate(self, value, *args, **kwargs):
        base_kwargs = dict(kwargs)
        row_number = base_kwargs.pop("row_number", None)
        source = base_kwargs.pop("source", None)
        node = base_kwargs.pop("node", None)
        nodeid = base_kwargs.pop("nodeid", None)
        strict = base_kwargs.pop("strict", False)

        # Keep base non-localized-string validation.
        errors = super(BNGMapReferenceDataType, self).validate(
            value,
            row_number=row_number,
            source=source,
            node=node,
            nodeid=nodeid,
            strict=strict,
            **base_kwargs,
        )

        if value is None or errors:
            return errors

        errors.extend(
            self.validate_grid_reference_value(value, row_number=row_number, source=source)
        )

        return errors
    
    
    def convert_to_latlong(self, value):
    
        _, _, twelve_figure_value = self.split_reference_into_parts(value)
        eastings = twelve_figure_value[0:len(twelve_figure_value)//2]
        northings = twelve_figure_value[len(twelve_figure_value)//2:]

        osgb36PointString = "POINT (" + eastings + " " + northings + ")"
        osgb36Point = GEOSGeometry(osgb36PointString, srid=27700)
        osgb36Point.transform(4326, False)
        pointGeoJSON = json.loads(osgb36Point.geojson)

        return pointGeoJSON
    
    
    def append_to_document(self, document, nodevalue, nodeid, tile, provisional=False):

        dt = datetime.now()

        uuidForRecord = uuid.uuid4().hex
        geometry_value = self.convert_to_latlong(nodevalue)
        bng_map_feature = {
            "geometry": geometry_value,
            "type": "Feature",
            "id": str(uuidForRecord),
            "properties": {
                "datetime": dt.strftime("%d/%m/%Y %H:%M:%S"),
                "bng_map_ref": str(nodevalue),
            },
        }

        document["geometries"].append(
                {
                    "geom": bng_map_feature,
                    "nodegroup_id": tile.nodegroup_id,
                    "provisional": provisional,
                    "tileid": tile.pk,
                }
        )

        '''
        document["points"].append(
                {
                    "point": {"lon": centerx, "lat": centery},
                    "nodegroup_id": tile.nodegroup_id,
                    "provisional": provisional,
                }
            )'''


# Self-register this handler for the 'bng_map_reference' grid reference type.
from arches_map_references.datatypes.map_references import MAP_REFERENCE_HANDLERS  # noqa: E402
MAP_REFERENCE_HANDLERS[GRID_REFERENCE_OPTION["id"]] = BNGMapReferenceDataType