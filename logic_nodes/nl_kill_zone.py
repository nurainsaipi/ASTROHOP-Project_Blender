# MACHINE GENERATED
import bge, bpy, sys
import mathutils
import math
from collections import OrderedDict
from mathutils import Vector


class kill_zone_Tree():

    def __init__(self, game_object, component=None, exec_cond="", startup=False):
        import uplogic
        from uplogic import nodes, utils
        from uplogic.nodes.logictree import ULLogicTree
        from uplogic.utils import OPERATORS, LOGIC_OPERATORS, MATH_OPERATORS
        from uplogic import console
        from uplogic.nodes.conditions import ULCollision
        from uplogic.nodes.parameters import ULGetProperty
        from uplogic.nodes.parameters import MathNode
        from uplogic.nodes.actions import ULSetProperty
        from uplogic.nodes.parameters import ULGetObject
        from uplogic.nodes.actions import ULSetGameObjectAttribue

        self.condition = exec_cond
        owner = self.owner = game_object
        scene = self.scene = bge.logic.getCurrentScene()
        network = self.network = ULLogicTree()
        network.component = component
        NLConditionCollisionNode000 = ULCollision()
        NLGameObjectPropertyParameterNode001 = ULGetProperty()
        LogicNodeMath002 = MathNode()
        NLSetGameObjectGamePropertyActionNode003 = ULSetProperty()
        NLActionFindObjectNode004 = ULGetObject()
        NLSetObjectAttributeActionNode005 = ULSetGameObjectAttribue()
        NLConditionCollisionNode000.pulse = False
        NLConditionCollisionNode000.game_object = scene.objects.get("kill zone", "kill zone")
        NLConditionCollisionNode000.use_mat = False
        NLConditionCollisionNode000.prop = ""
        NLGameObjectPropertyParameterNode001.mode = 0
        NLGameObjectPropertyParameterNode001.game_object = scene.objects.get("Player", "Player")
        NLGameObjectPropertyParameterNode001.property_name = "lives"
        LogicNodeMath002.operator = MATH_OPERATORS[1]
        LogicNodeMath002.clamp = False
        LogicNodeMath002.value_a = NLGameObjectPropertyParameterNode001.OUT
        LogicNodeMath002.value_b = 1.0
        NLSetGameObjectGamePropertyActionNode003.mode = 0
        NLSetGameObjectGamePropertyActionNode003.condition = NLConditionCollisionNode000.COLLISION
        NLSetGameObjectGamePropertyActionNode003.game_object = scene.objects.get("Player", "Player")
        NLSetGameObjectGamePropertyActionNode003.property_name = "lives"
        NLSetGameObjectGamePropertyActionNode003.property_value = LogicNodeMath002.RESULT
        NLActionFindObjectNode004.game_object = scene.objects.get("Platform_Start", "Platform_Start")
        NLSetObjectAttributeActionNode005.value_type = 'worldPosition'
        NLSetObjectAttributeActionNode005.condition = NLSetGameObjectGamePropertyActionNode003.OUT
        NLSetObjectAttributeActionNode005.xyz = dict(x=True, y=True, z=True)
        NLSetObjectAttributeActionNode005.game_object = scene.objects.get("Player", "Player")
        NLSetObjectAttributeActionNode005.attribute_value = mathutils.Vector((-465.7300109863281, -19.43199920654297, 10.800000190734863))
        network.add_cell(NLConditionCollisionNode000)
        network.add_cell(NLActionFindObjectNode004)
        network.add_cell(NLGameObjectPropertyParameterNode001)
        network.add_cell(LogicNodeMath002)
        network.add_cell(NLSetGameObjectGamePropertyActionNode003)
        network.add_cell(NLSetObjectAttributeActionNode005)

        owner["IGNLTree_kill_zone"] = network
        network._owner = game_object
        network.setup()
        network.stopped = not owner.get('NL__kill_zone')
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


class kill_zone(bge.types.KX_PythonComponent):
    args = OrderedDict([
        ("OnlyRunAtStartup", False),
        ("ExecutionCondition", "")
    ])

    def start(self, args):
        self.logictree = kill_zone_Tree(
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
    return kill_zone_Tree(obj)


