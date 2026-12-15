# MACHINE GENERATED
import bge, bpy, sys
import mathutils
import math
from collections import OrderedDict
from mathutils import Vector


class Logic_Node_Editor001_Tree():

    def __init__(self, game_object, component=None, exec_cond="", startup=False):
        import uplogic
        from uplogic import nodes, utils
        from uplogic.nodes.logictree import ULLogicTree
        from uplogic.utils import OPERATORS, LOGIC_OPERATORS, MATH_OPERATORS
        from uplogic import console
        from uplogic.nodes.actions import ULMouseLook
        from uplogic.nodes.conditions import ULOnUpdate

        self.condition = exec_cond
        owner = self.owner = game_object
        scene = self.scene = bge.logic.getCurrentScene()
        network = self.network = ULLogicTree()
        network.component = component
        NLActionMouseLookNode000 = ULMouseLook()
        NLOnUpdateConditionNode001 = ULOnUpdate()
        NLActionMouseLookNode000.axis = 1
        NLActionMouseLookNode000.center_mouse = False
        NLActionMouseLookNode000.condition = NLOnUpdateConditionNode001.OUT
        NLActionMouseLookNode000.game_object_x = None
        NLActionMouseLookNode000.game_object_y = None
        NLActionMouseLookNode000.inverted = [False, False]
        NLActionMouseLookNode000.sensitivity = 1.0
        NLActionMouseLookNode000.use_cap_z = False
        NLActionMouseLookNode000.use_cap_y = False
        NLActionMouseLookNode000.smooth = 0.0
        network.add_cell(NLOnUpdateConditionNode001)
        network.add_cell(NLActionMouseLookNode000)

        owner["IGNLTree_Logic_Node_Editor001"] = network
        network._owner = game_object
        network.setup()
        network.stopped = not owner.get('NL__Logic_Node_Editor001')
        self.consumed = startup

    def evaluate(self):
        if self.consumed:
            return
        owner = self.owner
        if self.condition:
            cond = owner[self.condition]
            if not cond: return
        network = self.network
        if network.stopped: return
        shutdown = network.evaluate()
        if shutdown is True:
            self.consumed = True


class Logic_Node_Editor001(bge.types.KX_PythonComponent):
    args = OrderedDict([
        ("OnlyRunAtStartup", False),
        ("ExecutionCondition", "")
    ])

    def start(self, args):
        self.logictree = Logic_Node_Editor001_Tree(
            self.object,
            component=self,
            exec_cond=args["ExecutionCondition"],
            startup=args["OnlyRunAtStartup"]
        )

        self.logictree.evaluate()

    def update(self):
        if not self.logictree.consumed:
            self.logictree.evaluate()


def get_tree(obj):
    return Logic_Node_Editor001_Tree(obj)


