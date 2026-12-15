# MACHINE GENERATED
import bge, bpy, sys
import mathutils
import math
from collections import OrderedDict
from mathutils import Vector


class Player_Tree():

    def __init__(self, game_object, component=None, exec_cond="", startup=False):
        import uplogic
        from uplogic import nodes, utils
        from uplogic.nodes.logictree import ULLogicTree
        from uplogic.utils import OPERATORS, LOGIC_OPERATORS, MATH_OPERATORS
        from uplogic import console
        from uplogic.nodes.conditions import ULKeyPressed
        from uplogic.nodes.actions import ULSetCharacterWalkDir
        from uplogic.nodes.actions import ULCharacterJump
        from uplogic.nodes.parameters import MathNode
        from uplogic.nodes.parameters import ULVectorXYZ
        from uplogic.nodes.conditions import ULOnUpdate

        self.condition = exec_cond
        owner = self.owner = game_object
        scene = self.scene = bge.logic.getCurrentScene()
        network = self.network = ULLogicTree()
        network.component = component
        NLKeyPressedCondition000 = ULKeyPressed()
        NLActionSetCharacterWalkDir001 = ULSetCharacterWalkDir()
        NLActionCharacterJump002 = ULCharacterJump()
        NLKeyPressedCondition003 = ULKeyPressed()
        NLKeyPressedCondition004 = ULKeyPressed()
        LogicNodeMath005 = MathNode()
        NLParameterVector3SimpleNode006 = ULVectorXYZ()
        NLOnUpdateConditionNode007 = ULOnUpdate()
        LogicNodeMath008 = MathNode()
        NLKeyPressedCondition000.input_type = 1
        NLKeyPressedCondition000.key_code = bge.events.DKEY
        NLActionSetCharacterWalkDir001.local = False
        NLActionSetCharacterWalkDir001.condition = NLOnUpdateConditionNode007.OUT
        NLActionSetCharacterWalkDir001.game_object = scene.objects.get("Player", "Player")
        NLActionSetCharacterWalkDir001.walkDir = NLParameterVector3SimpleNode006.OUTV
        NLActionCharacterJump002.condition = NLKeyPressedCondition004.OUT
        NLActionCharacterJump002.game_object = game_object
        NLKeyPressedCondition003.input_type = 1
        NLKeyPressedCondition003.key_code = bge.events.AKEY
        NLKeyPressedCondition004.input_type = 0
        NLKeyPressedCondition004.key_code = bge.events.WKEY
        LogicNodeMath005.operator = MATH_OPERATORS[1]
        LogicNodeMath005.clamp = False
        LogicNodeMath005.value_a = NLKeyPressedCondition000.OUT
        LogicNodeMath005.value_b = NLKeyPressedCondition003.OUT
        NLParameterVector3SimpleNode006.input_x = LogicNodeMath008.RESULT
        NLParameterVector3SimpleNode006.input_y = 0.0
        NLParameterVector3SimpleNode006.input_z = 0.0
        LogicNodeMath008.operator = MATH_OPERATORS[2]
        LogicNodeMath008.clamp = False
        LogicNodeMath008.value_a = LogicNodeMath005.RESULT
        LogicNodeMath008.value_b = 0.15000000596046448
        network.add_cell(NLKeyPressedCondition000)
        network.add_cell(NLKeyPressedCondition003)
        network.add_cell(LogicNodeMath005)
        network.add_cell(NLOnUpdateConditionNode007)
        network.add_cell(NLKeyPressedCondition004)
        network.add_cell(LogicNodeMath008)
        network.add_cell(NLActionCharacterJump002)
        network.add_cell(NLParameterVector3SimpleNode006)
        network.add_cell(NLActionSetCharacterWalkDir001)

        owner["IGNLTree_Player"] = network
        network._owner = game_object
        network.setup()
        network.stopped = not owner.get('NL__Player')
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


class Player(bge.types.KX_PythonComponent):
    args = OrderedDict([
        ("OnlyRunAtStartup", False),
        ("ExecutionCondition", ""),
        ("Property", 0.0),
        ("Property.001", 0.0)
    ])

    def start(self, args):
        self.logictree = Player_Tree(
            self.object,
            component=self,
            exec_cond=args["ExecutionCondition"],
            startup=args["OnlyRunAtStartup"]
        )
        self.property = args["Property"]
        self.property001 = args["Property.001"]

        self.logictree.evaluate()

    def update(self):
        if not self.logictree.consumed:
            self.logictree.evaluate()


def get_tree(obj):
    return Player_Tree(obj)


