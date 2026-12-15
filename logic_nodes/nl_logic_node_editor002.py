# MACHINE GENERATED
import bge, bpy, sys
import mathutils
import math
from collections import OrderedDict
from mathutils import Vector


class Logic_Node_Editor002_Tree():

    def __init__(self, game_object, component=None, exec_cond="", startup=False):
        import uplogic
        from uplogic import nodes, utils
        from uplogic.nodes.logictree import ULLogicTree
        from uplogic.utils import OPERATORS, LOGIC_OPERATORS, MATH_OPERATORS
        from uplogic import console

        self.condition = exec_cond
        owner = self.owner = game_object
        scene = self.scene = bge.logic.getCurrentScene()
        network = self.network = ULLogicTree()
        network.component = component

        owner["IGNLTree_Logic_Node_Editor002"] = network
        network._owner = game_object
        network.setup()
        network.stopped = not owner.get('NL__Logic_Node_Editor002')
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


class Logic_Node_Editor002(bge.types.KX_PythonComponent):
    args = OrderedDict([
        ("OnlyRunAtStartup", False),
        ("ExecutionCondition", "")
    ])

    def start(self, args):
        self.logictree = Logic_Node_Editor002_Tree(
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
    return Logic_Node_Editor002_Tree(obj)


