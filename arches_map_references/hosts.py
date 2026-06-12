import re
from django_hosts import patterns, host

host_patterns = patterns(
    "",
    host(
        re.sub(r"_", r"-", r"arches_map_references"),
        "arches_map_references.urls",
        name="arches_map_references",
    ),
)
