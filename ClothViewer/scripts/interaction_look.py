"""Engine-specific stocking materials for the lab's evaluated mesh copy."""

from importlib import import_module

import bpy


def stocking_material(source, engine):
    """Keep the add-on's engine defaults and transfer the authored garment values."""
    addon = next(
        key
        for key in bpy.context.preferences.addons.keys()
        if key.rsplit(".", 1)[-1] == "cyrene_silk_oneclick"
    )
    materials = import_module(f"{addon}.materials")
    preset, source_engine = materials.identify_material(source)
    if preset is None or engine == source_engine:
        return source
    target = materials.ensure_material(preset, engine).copy()
    target.use_fake_user = False
    source_group = next(n for n in source.node_tree.nodes if n.type == "GROUP")
    target_group = next(n for n in target.node_tree.nodes if n.type == "GROUP")
    # These are controls written by the viewer or baked into the shell. Keep
    # roughness, shadow handling and knit defaults from the target engine.
    controls = {
        materials.DENIER,
        materials.CUFF_TOP,
        materials.TOE,
        materials.OPEN_TOE,
        materials.OPEN_TOE_STYLE,
        materials.FISHNET_DENSITY,
        materials.FISHNET_WIDTH,
        "UV纵横比校正",
        *(
            label
            for name, label in vars(materials).items()
            if (name.startswith(("WET_", "TEAR_")) and isinstance(label, str))
        ),
    }
    for label in controls:
        a = source_group.inputs.get(label)
        b = target_group.inputs.get(label)
        if a is not None and b is not None and hasattr(a, "default_value") and not a.is_linked:
            b.default_value = a.default_value
    return target


def full_stocking_preview(mat):
    """Use the native Eevee surface instead of the add-on's lightweight raster branch."""
    outputs = [node for node in mat.node_tree.nodes if node.type == "OUTPUT_MATERIAL"]
    eevee = next((node for node in outputs if node.target == "EEVEE"), None)
    source = next((node for node in outputs if node.target == "ALL"), None)
    if eevee and source and source.inputs["Surface"].is_linked:
        mat.node_tree.links.new(source.inputs["Surface"].links[0].from_socket, eevee.inputs["Surface"])
