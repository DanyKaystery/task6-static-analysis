import base64

import javaobj
from javaobj.v1.beans import JavaClass, JavaObject, JavaString

_NUMBER_UID = -8742448824652078965
_PRIMITIVES: dict[type[object], tuple[str, int, str]] = {
    int: ("java.lang.Long", 4290774380558885855, "J"),
    float: ("java.lang.Double", -9172774392245257468, "D"),
    bool: ("java.lang.Boolean", -3665804199014368530, "Z"),
}
_READABLE_CLASSES = {description[0] for description in _PRIMITIVES.values()}


def _class_description(name: str, uid: int, field_type: str = "") -> JavaClass:
    descriptor = JavaClass()
    descriptor.name = name
    descriptor.serialVersionUID = uid
    descriptor.flags = 2
    descriptor.fields_names = ["value"] if field_type else []
    descriptor.fields_types = [JavaString(field_type)] if field_type else []
    return descriptor


def serialize_primitive(value: object) -> str:
    description = _PRIMITIVES.get(type(value))
    if description is None:
        raise TypeError("Only int, float and bool have a Java wire representation")
    if type(value) is int and not -(2**63) <= value < 2**63:
        raise ValueError("An integer must fit a Java long")
    name, uid, field_type = description
    descriptor = _class_description(name, uid, field_type)
    if name != "java.lang.Boolean":
        descriptor.superclass = _class_description("java.lang.Number", _NUMBER_UID)
    instance = JavaObject()
    instance.classdesc = descriptor
    setattr(instance, "value", value)
    return base64.b64encode(javaobj.dumps(instance)).decode("ascii")


def deserialize_primitive(encoded: str) -> object:
    if len(encoded) > 8192:
        raise ValueError("Serialized primitive exceeds the supported size")
    payload = base64.b64decode(encoded, validate=True)
    try:
        parsed: object = javaobj.loads(payload)
    except Exception as error:
        raise RuntimeError("Invalid Java serialization stream") from error
    descriptor: object = getattr(parsed, "classdesc", None)
    if getattr(descriptor, "name", None) not in _READABLE_CLASSES:
        raise ValueError("Unsupported serialized Java class")
    value: object = getattr(parsed, "value", None)
    if type(value) not in (int, float, bool):
        raise ValueError("Serialized body is not a supported primitive")
    return value
