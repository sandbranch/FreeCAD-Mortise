"""GUI commands. Each one ends in a single undo step (the task panels open
and commit or abort a document transaction)."""

import math

import FreeCAD as App
import FreeCADGui as Gui

from . import core, features, joints, taskpanels, traditions


def _selected_timbers():
    out = []
    for o in Gui.Selection.getSelection():  # in selection order
        if features.is_type(o, features.Member):
            o = features.timber_of(o) or o
        if features.is_type(o, features.Timber) and o not in out:
            out.append(o)
    return out


class NewTimberCommand:
    def GetResources(self):
        return {"Pixmap": features.icon("timber"),
                "MenuText": "New timber",
                "ToolTip": "New timber along a selected line or edge, between two "
                           "selected vertices, or from two points picked in the "
                           "3D view; set its section in the task panel"}

    def IsActive(self):
        return not Gui.Control.activeDialog()

    def Activated(self):
        doc = App.ActiveDocument or App.newDocument("Frame")
        preset = taskpanels.preset_from_selection()
        kw = {}
        if preset:
            kw = {"start": preset[0], "end": preset[1]}
        Gui.Selection.clearSelection()
        taskpanels.show_timber_panel(doc=doc, **kw)


class MortiseTenonCommand:
    def GetResources(self):
        return {"Pixmap": features.icon("joint"),
                "MenuText": "Mortise and tenon",
                "ToolTip": "Square-cut mortise and tenon between two selected "
                           "timbers: select the tenon timber first, then the one "
                           "that receives the mortise"}

    def IsActive(self):
        return len(_selected_timbers()) == 2 and not Gui.Control.activeDialog()

    def Activated(self):
        tenon, mortise = _selected_timbers()[:2]
        Gui.Selection.clearSelection()
        taskpanels.show_joint_panel(tenon=tenon, mortise=mortise)


OBLIQUE_DEG = 10.0   # an end entering this far off square is offered as a brace


def pick_joint(first, second):
    """(first, second, type) for the new-joint command: the type that fits
    how the members meet, members ordered as that type wants them. A
    clearly oblique end-to-side pair gets the brace tenon; a collinear pair
    the document tradition's preferred scarf; otherwise the first fitting
    type. type is None when nothing fits; then first is the connection kind."""
    a, b = features.frame_of(first.Member), features.frame_of(second.Member)
    kind = core.connect(a, b).kind
    offered = joints.for_kind(kind)
    if not offered:
        return kind, None, None
    jt, how = offered[0]
    names = [t.NAME for t, _ in offered]
    want = None
    if kind in (core.END_SIDE, core.SIDE_END) and "BraceTenon" in names:
        t, m = (a, b) if kind == core.END_SIDE else (b, a)
        if math.degrees(math.acos(min(1.0, abs(t.x.dot(m.x))))) < 90 - OBLIQUE_DEG:
            want = "BraceTenon"
    elif kind == core.COLLINEAR:
        trad = traditions.get(features.default_tradition(first.Document))
        want = trad.get("preferred_scarf")
    elif kind == core.CROSSING:
        # a crossing at different heights is a tie beam over a plate when a
        # tie lap can be made there (TRADA p50: modern framers prefer the cog)
        trad = traditions.get(features.default_tradition(first.Document))
        cand = trad.get("preferred_tie_lap")
        try:
            joints.layout(cand, a, b, Tradition=trad.name)
            want = cand
        except ValueError:
            want = None
    if want in names:
        jt, how = offered[names.index(want)]
    # the pick must actually build here; else the first offered type that does
    # (a brace lapped onto a post face is oblique but no brace tenon)
    order = [(jt, how)] + [o for o in offered if o[0] is not jt]
    if want == "BraceTenon":
        # a brace out of the plane square to the face: the compound brace
        # before any plain (oblique) mortise and tenon
        comp = [o for o in order if o[0].NAME == "CompoundBrace"]
        order = order[:1] + comp + [o for o in order[1:] if o not in comp]
    trad = traditions.get(features.default_tradition(first.Document))
    for cand, chow in order:
        x, y = (b, a) if chow == "swap" else (a, b)
        try:
            joints.layout(cand.NAME, x, y, Tradition=trad.name)
        except ValueError:
            continue
        jt, how = cand, chow
        break
    if how == "swap":
        first, second = second, first
    return first, second, jt.NAME


class JointCommand:
    def GetResources(self):
        return {"Pixmap": features.icon("joint"),
                "MenuText": "Joint",
                "ToolTip": "Joint between two selected timbers. Finds how they meet "
                           "(end to side, crossing, corner, collinear) and offers only "
                           "the joint types that fit: mortise and tenon, tusk tenon, "
                           "half lap (cross, end or tee lap), splayed scarf"}

    def IsActive(self):
        return len(_selected_timbers()) == 2 and not Gui.Control.activeDialog()

    def Activated(self):
        t1, t2 = _selected_timbers()[:2]
        first, second, jtype = pick_joint(t1, t2)
        if jtype is None:
            App.Console.PrintWarning(
                "Mortise: no joint type fits %s and %s (%s)\n"
                % (t1.Label, t2.Label, core.KIND_LABELS[first]))
            return
        Gui.Selection.clearSelection()
        taskpanels.show_joint_panel(tenon=first, mortise=second, joint_type=jtype)


class TyingJointCommand:
    def GetResources(self):
        return {"Pixmap": features.icon("joint"),
                "MenuText": "English tying joint",
                "ToolTip": "Jowl post, wall plate and tie beam (TRADA p116, Fig "
                           "5.31): select the three timbers in any order; makes the "
                           "post tenons into plate and tie and the cog of the tie "
                           "over the plate, as three ordinary joints"}

    def IsActive(self):
        return len(_selected_timbers()) == 3 and not Gui.Control.activeDialog()

    def Activated(self):
        ts = _selected_timbers()[:3]
        doc = ts[0].Document
        try:
            features.tying_roles(*ts)
        except ValueError as e:
            App.Console.PrintWarning("Mortise: %s\n" % e)
            return
        doc.openTransaction("English tying joint")
        try:
            js = features.make_tying_joint(*ts, doc=doc)
        except ValueError as e:
            doc.abortTransaction()
            App.Console.PrintWarning("Mortise: %s\n" % e)
            return
        doc.commitTransaction()
        doc.recompute()
        App.Console.PrintMessage("Mortise: English tying joint: %s\n"
                                 % ", ".join(j.Label for j in js))


def apply_tradition(doc, name, joints_too=False):
    """What the Tradition command does once the user has chosen: set the
    document's tradition for new joints and, if asked, switch every joint.
    One undo step."""
    doc.openTransaction("Set tradition")
    changed = features.set_default_tradition(doc, name, joints_too)
    doc.commitTransaction()
    doc.recompute()
    App.Console.PrintMessage("Mortise: new joints use %s%s\n"
                             % (name, "; %d joint(s) switched" % len(changed)
                                if joints_too else ""))
    return changed


class TraditionCommand:
    def GetResources(self):
        return {"MenuText": "Joint tradition...",
                "ToolTip": "Choose the joint layout tradition new joints in this "
                           "document start with (each joint keeps its own Tradition "
                           "property); optionally switch every existing joint too"}

    def IsActive(self):
        return App.ActiveDocument is not None and not Gui.Control.activeDialog()

    def Activated(self):
        from PySide import QtGui
        doc = App.ActiveDocument
        cur = features.default_tradition(doc)
        names = list(traditions.NAMES)
        name, ok = QtGui.QInputDialog.getItem(
            Gui.getMainWindow(), "Joint tradition",
            "Tradition for new joints in %s:" % doc.Label, names, names.index(cur), False)
        if not ok:
            return
        n = sum(1 for o in doc.Objects if features.is_type(o, features.Joint)
                and o.Tradition != name)
        too = False
        if n:
            too = QtGui.QMessageBox.question(
                Gui.getMainWindow(), "Joint tradition",
                "Also switch the %d existing joint(s) to %s? Their auto sizes "
                "will change; explicit values stay." % (n, name),
                QtGui.QMessageBox.Yes | QtGui.QMessageBox.No) == QtGui.QMessageBox.Yes
        apply_tradition(doc, name, too)


class RepairLinksCommand:
    def GetResources(self):
        return {"MenuText": "Repair joint links",
                "ToolTip": "Make every timber's Joints list match the joints that "
                           "reference its member (normally automatic)"}

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        doc = App.ActiveDocument
        doc.openTransaction("Repair joint links")
        n = features.sync_links(doc)
        doc.commitTransaction()
        doc.recompute()
        App.Console.PrintMessage("Mortise: %d timber(s) relinked\n" % n)


class BoxFrameCommand:
    def GetResources(self):
        return {"Pixmap": features.icon("timber"),
                "MenuText": "Box frame...",
                "ToolTip": "Generate a UK green oak box frame: jowl posts, wall "
                           "plates, tie beams with English tying joints, braces and "
                           "sills, all driven by a parameter spreadsheet"}

    def IsActive(self):
        return not Gui.Control.activeDialog()

    def Activated(self):
        taskpanels.show_frame_panel()


class NewFrameCommand:
    def GetResources(self):
        return {"Pixmap": features.icon("timber"),
                "MenuText": "New frame...",
                "ToolTip": "Start a frame from the example library (box frames, cruck "
                           "houses and halls, a cruck house with timber-framed gables, "
                           "a Dutch barn); change any part of it later with Edit frame"}

    def IsActive(self):
        return not Gui.Control.activeDialog()

    def Activated(self):
        taskpanels.show_new_frame_panel()


class EditFrameCommand:
    def GetResources(self):
        return {"Pixmap": features.icon("timber"),
                "MenuText": "Edit frame...",
                "ToolTip": "Change a generated frame: the bays, the bent on each grid "
                           "line (e.g. closed trusses at the gables, open arch-braced "
                           "ones inside), which plates, braces and roof it has, and the "
                           "joint tradition; the frame is rebuilt in place"}

    def IsActive(self):
        return App.ActiveDocument is not None and not Gui.Control.activeDialog()

    def Activated(self):
        taskpanels.show_edit_frame_panel()


class CruckFrameCommand:
    def GetResources(self):
        return {"Pixmap": features.icon("timber"),
                "MenuText": "Cruck frame...",
                "ToolTip": "Generate a cruck frame: pairs of curved blades (full, "
                           "raised or base crucks) with a crossed, saddle, yoke or "
                           "butted apex, lapped and pegged tie beams and collars, "
                           "trenched purlins, wind braces and a ridge, all driven by a "
                           "parameter spreadsheet"}

    def IsActive(self):
        return not Gui.Control.activeDialog()

    def Activated(self):
        taskpanels.show_cruck_panel()


class GermanRoofCommand:
    def GetResources(self):
        return {"Pixmap": features.icon("timber"),
                "MenuText": "Collar roof (Kehlbalkendach)...",
                "ToolTip": "Generate a German collar beam roof: rafter couples on "
                           "their own tie beams, lapped and pegged collars, and "
                           "optionally a standing Stuhl in every Binder (posts, sill, "
                           "plate, lapped Steigstreben, head braces), all driven by a "
                           "parameter spreadsheet"}

    def IsActive(self):
        return not Gui.Control.activeDialog()

    def Activated(self):
        taskpanels.show_german_roof_panel()


class WagoyaCommand:
    def GetResources(self):
        return {"Pixmap": features.icon("timber"),
                "MenuText": "Wagoya (Japanese frame)...",
                "ToolTip": "Generate a Japanese wagoya frame on the ken grid: "
                           "groundsills, columns, hari with the keta cogged on their "
                           "ends, koya-zuka carrying purlins and ridge, rafters housed "
                           "into keta and purlins, kama tsugi and okkake splices, all "
                           "driven by a parameter spreadsheet"}

    def IsActive(self):
        return not Gui.Control.activeDialog()

    def Activated(self):
        taskpanels.show_wagoya_panel()


class ChineseHallCommand:
    def GetResources(self):
        return {"Pixmap": features.icon("timber"),
                "MenuText": "Song hall (Chinese frame)...",
                "ToolTip": "Generate a Chinese hall after the Song building manual "
                           "(Yingzao fashi): transverse frames after one of its "
                           "eighteen frameworks, stacked beams and short posts under "
                           "a juzhe roof, purlins, rafters and architraves, sized in "
                           "fen and driven by a parameter spreadsheet"}

    def IsActive(self):
        return not Gui.Control.activeDialog()

    def Activated(self):
        taskpanels.show_chinese_hall_panel()

class LannaCommand:
    def GetResources(self):
        return {"Pixmap": features.icon("timber"),
                "MenuText": "Lanna house (northern Thai)...",
                "ToolTip": "Generate a northern Thai house on stilts on the tang yo "
                           "system: pillars, flat crosswise beams, scissor-crossed "
                           "inclined members with a collar, purlins for the concave "
                           "roof, eaves arms keyed through the pillars, driven by a "
                           "parameter spreadsheet"}

    def IsActive(self):
        return not Gui.Control.activeDialog()

    def Activated(self):
        taskpanels.show_lanna_panel()


class SquareRuleCommand:
    def GetResources(self):
        return {"Pixmap": features.icon("timber"),
                "MenuText": "Square rule frame (American)...",
                "ToolTip": "Generate Will Beemer's square rule core frame: sills, "
                           "posts, plates, tie beams with wedged half dovetails, "
                           "braces, girts, door posts, joists in drop-in pockets, "
                           "rafters with step laps and tongue and fork peaks, all "
                           "driven by a parameter spreadsheet"}

    def IsActive(self):
        return not Gui.Control.activeDialog()

    def Activated(self):
        taskpanels.show_square_rule_panel()


class EnglishBarnCommand:
    def GetResources(self):
        return {"Pixmap": features.icon("timber"),
                "MenuText": "English barn (American)...",
                "ToolTip": "Generate Jack Sobon's three bay, side entrance 30 x 40 ft "
                           "English barn: dropped tie beams with wedged dovetail "
                           "through tenons, door headers, girts, braces, purlin plates "
                           "or collars, the peak on the equilateral triangle, all "
                           "driven by a parameter spreadsheet"}

    def IsActive(self):
        return not Gui.Control.activeDialog()

    def Activated(self):
        taskpanels.show_english_barn_panel()


class DutchBarnCommand:
    def GetResources(self):
        return {"Pixmap": features.icon("timber"),
                "MenuText": "Dutch barn (American)...",
                "ToolTip": "Generate Jack Sobon's New World Dutch barn: H-bents of "
                           "aisle posts and anchorbeams with wedged extended through "
                           "tenons, purlin plates with wind braces, low stud side "
                           "walls, rafters over both plates, all driven by a "
                           "parameter spreadsheet"}

    def IsActive(self):
        return not Gui.Control.activeDialog()

    def Activated(self):
        taskpanels.show_dutch_barn_panel()


class ReciprocalCommand:
    def GetResources(self):
        return {"Pixmap": features.icon("timber"),
                "MenuText": "Reciprocal frame roof...",
                "ToolTip": "Generate a reciprocal frame roof after Olga Popovic "
                           "Larsen: beams each resting in a notch on the next round "
                           "a central opening, posts under the outer ends, all "
                           "driven by a parameter spreadsheet"}

    def IsActive(self):
        return not Gui.Control.activeDialog()

    def Activated(self):
        taskpanels.show_reciprocal_panel()


class CapeCommand:
    def GetResources(self):
        return {"Pixmap": features.icon("timber"),
                "MenuText": "Cape...",
                "ToolTip": "Generate the New England cape of Elliott and Wallas: "
                           "chimney girts, summers, joists, braced posts, principal "
                           "rafters, collars and purlins, all driven by a parameter "
                           "spreadsheet"}

    def IsActive(self):
        return not Gui.Control.activeDialog()

    def Activated(self):
        taskpanels.show_cape_panel()


class ModularFrameCommand:
    def GetResources(self):
        return {"Pixmap": features.icon("timber"),
                "MenuText": "Modular post and beam frame...",
                "ToolTip": "Generate a modular post and beam frame after James "
                           "Mitchell's grid plan: posts on a grid, plates and sills "
                           "half lapped and scarfed, tie beams with housed dovetails, "
                           "half lap dovetail knee braces, all driven by a parameter "
                           "spreadsheet"}

    def IsActive(self):
        return not Gui.Control.activeDialog()

    def Activated(self):
        taskpanels.show_modular_panel()


class AssemblyOrderCommand:
    def GetResources(self):
        return {"MenuText": "Assembly order",
                "ToolTip": "Work out from the built geometry in which order the "
                           "timbers go together by straight moves, which ones go in "
                           "together, and which can be let in last (Report view)"}

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        from . import assembly
        doc = App.ActiveDocument
        _an, plan = features.assembly_plan(doc)
        if plan is None:
            App.Console.PrintMessage("Mortise: no timbers in the document\n")
            return
        App.Console.PrintMessage("Mortise: assembly order of %s\n  %s\n"
                                 % (doc.Label, "\n  ".join(assembly.lines(plan))))


class CutListCommand:
    def GetResources(self):
        return {"MenuText": "Cut list",
                "ToolTip": "Write the cut list (each timber's section and length "
                           "including tenons, joints, pegs and wedges, totals per peg "
                           "diameter and per section) into a CutList spreadsheet, and "
                           "to <document>_cutlist.csv beside a saved document"}

    def IsActive(self):
        return App.ActiveDocument is not None and not Gui.Control.activeDialog()

    def Activated(self):
        import os
        doc = App.ActiveDocument
        doc.openTransaction("Cut list")
        try:
            sheet, table = features.make_cut_list_sheet(doc)
        except ValueError as e:
            doc.abortTransaction()
            App.Console.PrintWarning("Mortise: %s\n" % e)
            return
        doc.commitTransaction()
        msg = "Mortise: cut list in %s (%d rows)" % (sheet.Label, len(table))
        if doc.FileName:
            path = os.path.splitext(doc.FileName)[0] + "_cutlist.csv"
            features.write_cut_list_csv(doc, path)
            msg += ", %s" % path
        App.Console.PrintMessage(msg + "\n")


class ReportCommand:
    def GetResources(self):
        return {"MenuText": "Frame report",
                "ToolTip": "Write a one page HTML summary of the frame beside the saved "
                           "document: overview, cut list, pegs, every joint with its "
                           "tradition and where each proportion comes from, warnings"}

    def IsActive(self):
        return App.ActiveDocument is not None and not Gui.Control.activeDialog()

    def Activated(self):
        import os
        doc = App.ActiveDocument
        if not doc.FileName:
            App.Console.PrintWarning("Mortise: save the document first; the report is "
                                     "written beside it\n")
            return
        path = os.path.splitext(doc.FileName)[0] + "_report.html"
        data = features.write_report(doc, path)
        App.Console.PrintMessage("Mortise: frame report %s (%d joints, %d warnings)\n"
                                 % (path, len(data["joints"]), len(data["warnings"])))


class ShopDrawingsCommand:
    def GetResources(self):
        return {"MenuText": "Shop drawings",
                "ToolTip": "A TechDraw page per selected timber (all timbers if none "
                           "is selected): the four faces and both ends with hidden "
                           "edges, overall length and running dimensions of every "
                           "joint feature; DXF of each page beside a saved document. "
                           "Pages are frozen: run it again on a timber after editing "
                           "it (its old page is replaced)"}

    def IsActive(self):
        return App.ActiveDocument is not None and not Gui.Control.activeDialog()

    def Activated(self):
        import os
        from . import drawings
        doc = App.ActiveDocument
        sel = _selected_timbers()
        doc.openTransaction("Shop drawings")
        out = drawings.make_shop_drawings(doc, sel or None)
        doc.commitTransaction()
        for page, _v, _d in out:
            if doc.FileName:
                drawings.export_dxf(page, os.path.splitext(doc.FileName)[0] + "_%s.dxf"
                                    % page.Name)
        App.Console.PrintMessage("Mortise: %d shop drawing page(s); pages are frozen, "
                                 "make them again after editing a timber\n" % len(out))


class ExportBTLxCommand:
    def GetResources(self):
        return {"MenuText": "Export BTLx",
                "ToolTip": "Write <document>.btlx (BTLx 2.3.1, design2machine) beside "
                           "the saved document: every timber as a part with its "
                           "JackRafterCuts, Tenons, Mortises and Drillings where the "
                           "mapping is clear; what is not exported is listed per part"}

    def IsActive(self):
        doc = App.ActiveDocument
        return doc is not None and bool(doc.FileName) and not Gui.Control.activeDialog()

    def Activated(self):
        import os
        doc = App.ActiveDocument
        path = os.path.splitext(doc.FileName)[0] + ".btlx"
        parts = features.export_btlx(doc, path)
        n = sum(len(p.processings) for p in parts)
        skipped = sum(len(p.skipped) for p in parts)
        App.Console.PrintMessage("Mortise: %s: %d parts, %d processings, %d item(s) not "
                                 "exported (see each part's NotExported attribute)\n"
                                 % (path, len(parts), n, skipped))


class ExportIFCCommand:
    def GetResources(self):
        return {"MenuText": "Export IFC",
                "ToolTip": "Write <document>.ifc (IFC4) beside the saved document: "
                           "every timber as a column, beam or member with its exact "
                           "machined shape, wood material and section, pegs as "
                           "fasteners, joints as connections, frames as assemblies "
                           "(needs IfcOpenShell, shipped with FreeCAD's BIM workbench)"}

    def IsActive(self):
        doc = App.ActiveDocument
        return doc is not None and bool(doc.FileName) and not Gui.Control.activeDialog()

    def Activated(self):
        import os
        from . import ifc
        if not ifc.available():
            App.Console.PrintError("Mortise: IfcOpenShell is not available in this "
                                   "FreeCAD, so no IFC can be written\n")
            return
        doc = App.ActiveDocument
        path = os.path.splitext(doc.FileName)[0] + ".ifc"
        n = ifc.export(doc, path)
        App.Console.PrintMessage(
            "Mortise: %s: %d columns, %d beams, %d members, %d pegs, %d wedges, "
            "%d joints, %d assemblies\n" % (path, n["IfcColumn"], n["IfcBeam"],
                                            n["IfcMember"], n["pegs"], n["wedges"],
                                            n["connections"], n["assemblies"]))


Gui.addCommand("Mortise_NewTimber", NewTimberCommand())
Gui.addCommand("Mortise_ExportIFC", ExportIFCCommand())
Gui.addCommand("Mortise_ExportBTLx", ExportBTLxCommand())
Gui.addCommand("Mortise_ShopDrawings", ShopDrawingsCommand())
Gui.addCommand("Mortise_CutList", CutListCommand())
Gui.addCommand("Mortise_Report", ReportCommand())
Gui.addCommand("Mortise_BoxFrame", BoxFrameCommand())
Gui.addCommand("Mortise_CruckFrame", CruckFrameCommand())
Gui.addCommand("Mortise_EditFrame", EditFrameCommand())
Gui.addCommand("Mortise_NewFrame", NewFrameCommand())
Gui.addCommand("Mortise_GermanRoof", GermanRoofCommand())
Gui.addCommand("Mortise_Wagoya", WagoyaCommand())
Gui.addCommand("Mortise_ChineseHall", ChineseHallCommand())
Gui.addCommand("Mortise_Lanna", LannaCommand())
Gui.addCommand("Mortise_SquareRule", SquareRuleCommand())
Gui.addCommand("Mortise_EnglishBarn", EnglishBarnCommand())
Gui.addCommand("Mortise_DutchBarn", DutchBarnCommand())
Gui.addCommand("Mortise_Reciprocal", ReciprocalCommand())
Gui.addCommand("Mortise_Cape", CapeCommand())
Gui.addCommand("Mortise_ModularFrame", ModularFrameCommand())
Gui.addCommand("Mortise_AssemblyOrder", AssemblyOrderCommand())
Gui.addCommand("Mortise_Joint", JointCommand())
Gui.addCommand("Mortise_MortiseTenon", MortiseTenonCommand())
Gui.addCommand("Mortise_RepairLinks", RepairLinksCommand())
Gui.addCommand("Mortise_Tradition", TraditionCommand())
Gui.addCommand("Mortise_TyingJoint", TyingJointCommand())

TOOLBAR = ["Mortise_NewTimber", "Mortise_Joint", "Mortise_MortiseTenon", "Mortise_NewFrame",
           "Mortise_EditFrame",
           "Mortise_TyingJoint"]
MENU = TOOLBAR + ["Separator", "Mortise_BoxFrame", "Mortise_CruckFrame",
                  "Mortise_GermanRoof",
                  "Mortise_Wagoya", "Mortise_ChineseHall", "Mortise_Lanna",
                  "Mortise_SquareRule",
                  "Mortise_EnglishBarn",
                  "Mortise_DutchBarn", "Mortise_Reciprocal", "Mortise_ModularFrame",
                  "Mortise_Cape",
                  "Separator", "Mortise_CutList", "Mortise_AssemblyOrder",
                  "Mortise_Report", "Mortise_ShopDrawings", "Mortise_ExportBTLx",
                  "Mortise_ExportIFC",
                  "Separator", "Mortise_Tradition", "Mortise_RepairLinks"]
