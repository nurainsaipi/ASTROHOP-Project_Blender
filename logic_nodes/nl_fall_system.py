# MACHINE GENERATED
import bge, bpy, sys
import mathutils
import math
from collections import OrderedDict
from mathutils import Vector


class Fall_System_Tree():

    def __init__(self, game_object, component=None, exec_cond="", startup=False):
        import uplogic
        from uplogic import nodes, utils
        from uplogic.nodes.logictree import ULLogicTree
        from uplogic.utils import OPERATORS, LOGIC_OPERATORS, MATH_OPERATORS
        from uplogic import console
        from uplogic.nodes.conditions import ULOnUpdate
        from uplogic.nodes.parameters import ULObjectAttribute
        from uplogic.nodes.parameters import ULVectorSplitXYZ
        from uplogic.nodes.conditions import ULCompare
        from uplogic.nodes.conditions import ULTrueFalse
        from uplogic.nodes.parameters import ULGetProperty
        from uplogic.nodes.parameters import MathNode

        self.condition = exec_cond
        owner = self.owner = game_object
        scene = self.scene = bge.logic.getCurrentScene()
        network = self.network = ULLogicTree()
        network.component = component
        NLOnUpdateConditionNode000 = ULOnUpdate()
        NLObjectAttributeParameterNode001 = ULObjectAttribute()
        NLParameterVector3SplitNode002 = ULVectorSplitXYZ()
        NLConditionLogicOperation003 = ULCompare()
        NLParameterSwitchValue004 = ULTrueFalse()
        NLGameObjectPropertyParameterNode005 = ULGetProperty()
        LogicNodeMath006 = MathNode()
        NLObjectAttributeParameterNode001.attribute_name = 'worldPosition'
        NLObjectAttributeParameterNode001.game_object = scene.objects.get("Player", "Player")
        NLParameterVector3SplitNode002.input_v = NLObjectAttributeParameterNode001.OUT
        NLConditionLogicOperation003.operator = 3
        NLConditionLogicOperation003.param_a = NLParameterVector3SplitNode002.OUTZ
        NLConditionLogicOperation003.param_b = 0.0
        NLParameterSwitchValue004.state = NLConditionLogicOperation003.RESULT
        NLGameObjectPropertyParameterNode005.mode = 0
        NLGameObjectPropertyParameterNode005.game_object = scene.objects.get("Player", "Player")
        NLGameObjectPropertyParameterNode005.property_name = "lives"
        LogicNodeMath006.operator = MATH_OPERATORS[1]
        LogicNodeMath006.clamp = False
        LogicNodeMath006.value_a = 0.0
        LogicNodeMath006.value_b = 0.0
        network.add_cell(NLOnUpdateConditionNode000)
        network.add_cell(NLGameObjectPropertyParameterNode005)
        network.add_cell(NLObjectAttributeParameterNode001)
        network.add_cell(LogicNodeMath006)
        network.add_cell(NLParameterVector3SplitNode002)
        network.add_cell(NLConditionLogicOperation003)
        network.add_cell(NLParameterSwitchValue004)

        owner["IGNLTree_Fall_System"] = network
        network._owner = game_object
        network.setup()
        network.stopped = not owner.get('NL__Fall_System')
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


class Fall_System(bge.types.KX_PythonComponent):
    args = OrderedDict([
        ("OnlyRunAtStartup", False),
        ("ExecutionCondition", "")
    ])

    def start(self, args):
        self.logictree = Fall_System_Tree(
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
    return Fall_System_Tree(obj)


