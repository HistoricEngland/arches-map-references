import ast
import glob
import os


def get_grid_reference_options():
    """Discover GRID_REFERENCE_OPTION dicts from all map_references datatype modules.

    Uses ast.parse rather than importlib so the modules are never executed —
    avoiding the Widget.objects.get() calls that require a live database.
    """
    options = []
    _map_refs_dir = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "datatypes",
        "map_references",
    )
    for _filepath in sorted(glob.glob(os.path.join(_map_refs_dir, "*.py"))):
        if os.path.basename(_filepath) == "__init__.py":
            continue
        with open(_filepath) as _f:
            _tree = ast.parse(_f.read(), filename=_filepath)
        for _node in ast.walk(_tree):
            if isinstance(_node, ast.Assign):
                for _target in _node.targets:
                    if (
                        isinstance(_target, ast.Name)
                        and _target.id == "GRID_REFERENCE_OPTION"
                    ):
                        options.append(ast.literal_eval(_node.value))
    return options