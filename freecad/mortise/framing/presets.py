"""The buildings the workbench used to generate whole, as recipes: a
starting point to change, not a fixed frame. Each returns a ``Recipe``;
``framing.build`` makes it."""

from . import Recipe

from .box import TRUSS_ROOFS as BOX_TRUSS


def box_frame(bays=1, braces="Straight", sills=True, roof="None", stub=False):
    """The UK green oak box frame (``frames.box_frame``)."""
    blocks = [{"block": "BoxRuns", "sills": bool(sills)}, {"block": "BoxWallBraces"}]
    if roof == "Coupled rafters":
        blocks.append({"block": "BoxCoupledRoof"})
    elif roof in BOX_TRUSS:
        blocks.append({"block": "BoxTrussRoof", "truss": BOX_TRUSS[roof]})
    opts = {"braces": braces, "roof": roof}
    if stub:
        opts["stub"] = True
    return Recipe("box", bays, [{"bent": "BoxBent"}] * (max(int(bays), 0) + 1), blocks,
                  opts, label="Box frame")


def cruck_frame(bays=1, cruck="Full", apex="Crossed", plates="Tie ends", braces="Straight",
                roof="Common rafters", sills=True, arch="None"):
    """A cruck frame (``crucks.cruck_frame``): the same truss on every
    line; change a line's ``plates`` or ``arch`` to mix closed and open
    trusses."""
    blocks = [{"block": "CruckRuns", "sills": bool(sills)}, {"block": "CruckWindBraces"}]
    if roof == "Common rafters":
        blocks.append({"block": "CruckRafters"})
    lines = [{"bent": "CruckTruss", "plates": plates, "arch": arch}
             for _ in range(max(int(bays), 0) + 1)]
    return Recipe("cruck", bays, lines, blocks,
                  {"cruck": cruck, "apex": apex, "braces": braces, "roof": roof},
                  label="Cruck frame")


def dutch_barn(bays=4, sills=True):
    """Sobon's New World Dutch barn (``dutch_barn.dutch_barn``)."""
    blocks = [{"block": "DutchRuns", "sills": bool(sills)}, {"block": "DutchStudWalls"},
              {"block": "DutchWindBraces"}, {"block": "DutchRafters"}]
    return Recipe("dutch", bays, [{"bent": "DutchBent"}] * (max(int(bays), 0) + 1), blocks,
                  {}, label="Dutch barn")


def a_frame(bays=3, apex="Bridle", purlins=2, sills=True):
    """An A-frame (``framing.aframe``): a couple on every line."""
    return Recipe("aframe", bays, [{"bent": "AFrameCouple"}] * (max(int(bays), 0) + 1),
                  [{"block": "AFrameRuns", "sills": bool(sills)}],
                  {"apex": apex, "purlins": int(purlins)}, label="A-frame")


PRESETS = {"Box frame": box_frame, "Cruck frame": cruck_frame, "Dutch barn": dutch_barn,
           "A-frame": a_frame}
