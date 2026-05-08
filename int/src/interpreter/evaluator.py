"""Evaluator module."""

from __future__ import annotations

from typing import Any, TextIO

from interpreter.error_codes import ErrorCode
from interpreter.exceptions import InterpreterError
from interpreter.input_model import Block, Expr, Literal, Program, Send
from interpreter.memory import BuiltinMethod, Environment, SolClass, SolInstance, SolMethod


def is_subclass_of(cls: SolClass, target_name: str) -> bool:
    current: SolClass | None = cls
    while current is not None:
        if current.name == target_name:
            return True
        current = current.parent
    return False


def obj_is_nil(
    receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator
) -> SolInstance:
    evaluator._require_argc("isNil", args, 0)
    return evaluator.false_instance


def obj_is_number(
    receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator
) -> SolInstance:
    evaluator._require_argc("isNumber", args, 0)
    return evaluator.false_instance


def obj_is_boolean(
    receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator
) -> SolInstance:
    evaluator._require_argc("isBoolean", args, 0)
    return evaluator.false_instance


def obj_is_string(
    receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator
) -> SolInstance:
    evaluator._require_argc("isString", args, 0)
    return evaluator.false_instance


def obj_is_block(
    receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator
) -> SolInstance:
    evaluator._require_argc("isBlock", args, 0)
    return evaluator.false_instance


def obj_as_string(
    receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator
) -> SolInstance:
    evaluator._require_argc("asString", args, 0)
    return evaluator._new_string("")


def obj_identical_to(
    receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator
) -> SolInstance:
    evaluator._require_argc("identicalTo:", args, 1)
    return evaluator._bool_instance(receiver is args[0])


def obj_equal_to(
    receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator
) -> SolInstance:
    evaluator._require_argc("equalTo:", args, 1)
    return evaluator._bool_instance(receiver is args[0])


def int_is_number(
    receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator
) -> SolInstance:
    evaluator._require_argc("isNumber", args, 0)
    return evaluator.true_instance


def int_as_string(
    receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator
) -> SolInstance:
    evaluator._require_argc("asString", args, 0)
    return evaluator._new_string(
        str(evaluator._require_integer(receiver, "Receiver must be Integer"))
    )


def int_print(receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator) -> SolInstance:
    evaluator._require_argc("print", args, 0)
    print(evaluator._require_integer(receiver, "Receiver must be Integer"), end="")
    return receiver


def int_plus(receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator) -> SolInstance:
    evaluator._require_argc("plus:", args, 1)
    left = evaluator._require_integer(receiver, "Receiver must be Integer")
    right = evaluator._require_integer(args[0])
    return evaluator._new_integer(left + right)


def int_minus(receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator) -> SolInstance:
    evaluator._require_argc("minus:", args, 1)
    left = evaluator._require_integer(receiver, "Receiver must be Integer")
    right = evaluator._require_integer(args[0])
    return evaluator._new_integer(left - right)


def int_times(receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator) -> SolInstance:
    evaluator._require_argc("times:", args, 1)
    left = evaluator._require_integer(receiver, "Receiver must be Integer")
    right = evaluator._require_integer(args[0])
    return evaluator._new_integer(left * right)


def int_div(receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator) -> SolInstance:
    evaluator._require_argc("divBy:", args, 1)
    left = evaluator._require_integer(receiver, "Receiver must be Integer")
    right = evaluator._require_integer(args[0])
    if right == 0:
        raise InterpreterError(ErrorCode.INT_INVALID_ARG, "Division by zero")
    return evaluator._new_integer(left // right)


def int_gt(receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator) -> SolInstance:
    evaluator._require_argc("greaterThan:", args, 1)
    left = evaluator._require_integer(receiver, "Receiver must be Integer")
    right = evaluator._require_integer(args[0])
    return evaluator._bool_instance(left > right)


def int_lt(receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator) -> SolInstance:
    evaluator._require_argc("lessThan:", args, 1)
    left = evaluator._require_integer(receiver, "Receiver must be Integer")
    right = evaluator._require_integer(args[0])
    return evaluator._bool_instance(left < right)


def int_equal(receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator) -> SolInstance:
    evaluator._require_argc("equalTo:", args, 1)
    if not is_subclass_of(args[0].sol_class, "Integer") or not isinstance(
        args[0]._internal_value, int
    ):
        return evaluator.false_instance
    left = evaluator._require_integer(receiver, "Receiver must be Integer")
    return evaluator._bool_instance(left == args[0]._internal_value)


def int_times_repeat(
    receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator
) -> SolInstance:
    # this method runs a block n-times
    # hopefully n is not super large
    evaluator._require_argc("timesRepeat:", args, 1)
    count = evaluator._require_integer(receiver, "Receiver must be Integer")
    block = args[0]
    if not is_subclass_of(block.sol_class, "Block"):
        raise InterpreterError(ErrorCode.INT_INVALID_ARG, "timesRepeat: expects Block")

    if count <= 0:
        return evaluator.nil_instance

    block_data = block._internal_value
    if not isinstance(block_data, dict):
        raise InterpreterError(ErrorCode.INT_DNU, "timesRepeat: invalid block")
    block_ast = block_data.get("ast")
    arity = block_ast.arity if block_ast is not None else 0
    if arity != 1:
        raise InterpreterError(ErrorCode.INT_DNU, "timesRepeat: block arity must be 0 or 1")

    last = evaluator.nil_instance
    for i in range(1, count + 1):
        last = block.send_message(
            "value:", [evaluator._new_integer(i)], evaluator, evaluator.global_env
        )
    return last


def str_is_string(
    receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator
) -> SolInstance:
    evaluator._require_argc("isString", args, 0)
    return evaluator.true_instance


def str_print(receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator) -> SolInstance:
    evaluator._require_argc("print", args, 0)
    print(evaluator._require_string(receiver, "Receiver must be String"), end="")
    return receiver


def str_concat(
    receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator
) -> SolInstance:
    evaluator._require_argc("concatenateWith:", args, 1)
    left = evaluator._require_string(receiver, "Receiver must be String")
    if not is_subclass_of(args[0].sol_class, "String") or not isinstance(
        args[0]._internal_value, str
    ):
        return evaluator.nil_instance
    right = args[0]._internal_value
    return evaluator._new_string(left + right)


def str_length(
    receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator
) -> SolInstance:
    evaluator._require_argc("length", args, 0)
    return evaluator._new_integer(
        len(evaluator._require_string(receiver, "Receiver must be String"))
    )


def str_as_integer(
    receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator
) -> SolInstance:
    evaluator._require_argc("asInteger", args, 0)
    value = evaluator._require_string(receiver, "Receiver must be String")
    try:
        parsed = int(value)
    except ValueError:
        return evaluator.nil_instance
    return evaluator._new_integer(parsed)


def str_equal(receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator) -> SolInstance:
    evaluator._require_argc("equalTo:", args, 1)
    left = evaluator._require_string(receiver, "Receiver must be String")
    if not is_subclass_of(args[0].sol_class, "String") or not isinstance(
        args[0]._internal_value, str
    ):
        return evaluator.false_instance
    return evaluator._bool_instance(left == args[0]._internal_value)


def str_substring(
    receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator
) -> SolInstance:
    evaluator._require_argc("startsWith:endsBefore:", args, 2)
    text = evaluator._require_string(receiver, "Receiver must be String")

    if not is_subclass_of(args[0].sol_class, "Integer") or not isinstance(
        args[0]._internal_value, int
    ):
        return evaluator.nil_instance
    if not is_subclass_of(args[1].sol_class, "Integer") or not isinstance(
        args[1]._internal_value, int
    ):
        return evaluator.nil_instance

    start = args[0]._internal_value
    end_before = args[1]._internal_value

    if start < 1 or end_before < 1:
        return evaluator.nil_instance
    if end_before <= start:
        return evaluator._new_string("")

    start_idx = start - 1
    end_idx = min(end_before - 1, len(text))
    if start_idx >= len(text):
        return evaluator._new_string("")
    if end_idx < start_idx:
        return evaluator._new_string("")

    return evaluator._new_string(text[start_idx:end_idx])


def str_as_string(
    receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator
) -> SolInstance:
    evaluator._require_argc("asString", args, 0)
    return receiver


def block_is_block(
    receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator
) -> SolInstance:
    evaluator._require_argc("isBlock", args, 0)
    return evaluator.true_instance


def block_while_true(
    receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator
) -> SolInstance:
    evaluator._require_argc("whileTrue:", args, 1)
    body = args[0]
    if not is_subclass_of(body.sol_class, "Block"):
        raise InterpreterError(ErrorCode.INT_INVALID_ARG, "whileTrue: expects Block")

    last = evaluator.nil_instance
    while True:
        cond = receiver.send_message("value", [], evaluator, evaluator.global_env)
        if cond is evaluator.false_instance:
            return last
        if cond is not evaluator.true_instance:
            raise InterpreterError(
                ErrorCode.INT_INVALID_ARG, "whileTrue: condition must be Boolean"
            )
        last = body.send_message("value", [], evaluator, evaluator.global_env)


def nil_is_nil(
    receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator
) -> SolInstance:
    evaluator._require_argc("isNil", args, 0)
    return evaluator.true_instance


def nil_as_string(
    receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator
) -> SolInstance:
    evaluator._require_argc("asString", args, 0)
    return evaluator._new_string("nil")


def bool_is_boolean(
    receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator
) -> SolInstance:
    evaluator._require_argc("isBoolean", args, 0)
    return evaluator.true_instance


def true_as_string(
    receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator
) -> SolInstance:
    evaluator._require_argc("asString", args, 0)
    return evaluator._new_string("true")


def false_as_string(
    receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator
) -> SolInstance:
    evaluator._require_argc("asString", args, 0)
    return evaluator._new_string("false")


def true_if_true_if_false(
    receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator
) -> SolInstance:
    evaluator._require_argc("ifTrue:ifFalse:", args, 2)
    if not is_subclass_of(args[0].sol_class, "Block"):
        raise InterpreterError(ErrorCode.INT_INVALID_ARG, "ifTrue:ifFalse: expects Block")
    return args[0].send_message("value", [], evaluator, evaluator.global_env)


def false_if_true_if_false(
    receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator
) -> SolInstance:
    evaluator._require_argc("ifTrue:ifFalse:", args, 2)
    if not is_subclass_of(args[1].sol_class, "Block"):
        raise InterpreterError(ErrorCode.INT_INVALID_ARG, "ifTrue:ifFalse: expects Block")
    return args[1].send_message("value", [], evaluator, evaluator.global_env)


def true_if_true(
    receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator
) -> SolInstance:
    evaluator._require_argc("ifTrue:", args, 1)
    if not is_subclass_of(args[0].sol_class, "Block"):
        raise InterpreterError(ErrorCode.INT_INVALID_ARG, "ifTrue: expects Block")
    return args[0].send_message("value", [], evaluator, evaluator.global_env)


def false_if_true(
    receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator
) -> SolInstance:
    evaluator._require_argc("ifTrue:", args, 1)
    return evaluator.nil_instance


def true_if_false(
    receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator
) -> SolInstance:
    evaluator._require_argc("ifFalse:", args, 1)
    return evaluator.nil_instance


def false_if_false(
    receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator
) -> SolInstance:
    evaluator._require_argc("ifFalse:", args, 1)
    if not is_subclass_of(args[0].sol_class, "Block"):
        raise InterpreterError(ErrorCode.INT_INVALID_ARG, "ifFalse: expects Block")
    return args[0].send_message("value", [], evaluator, evaluator.global_env)


def true_not(receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator) -> SolInstance:
    evaluator._require_argc("not", args, 0)
    return evaluator.false_instance


def false_not(receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator) -> SolInstance:
    evaluator._require_argc("not", args, 0)
    return evaluator.true_instance


def true_and(receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator) -> SolInstance:
    evaluator._require_argc("and:", args, 1)
    if not is_subclass_of(args[0].sol_class, "Block"):
        raise InterpreterError(ErrorCode.INT_INVALID_ARG, "and: expects Block")
    return args[0].send_message("value", [], evaluator, evaluator.global_env)


def false_and(receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator) -> SolInstance:
    evaluator._require_argc("and:", args, 1)
    return evaluator.false_instance


def true_or(receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator) -> SolInstance:
    evaluator._require_argc("or:", args, 1)
    return evaluator.true_instance


def false_or(receiver: SolInstance, args: list[SolInstance], evaluator: Evaluator) -> SolInstance:
    evaluator._require_argc("or:", args, 1)
    if not is_subclass_of(args[0].sol_class, "Block"):
        raise InterpreterError(ErrorCode.INT_INVALID_ARG, "or: expects Block")
    return args[0].send_message("value", [], evaluator, evaluator.global_env)


class Evaluator:
    """Main Evaluator class."""

    # the main brain that runs the show
    def __init__(self, program: Program, main_env: Environment):
        self.program = program
        self.classes: dict[str, SolClass] = {}
        self.global_env = main_env
        self.input_io: TextIO | None = None

        self.nil_instance: SolInstance
        self.true_instance: SolInstance
        self.false_instance: SolInstance

        # gotta load builtins first before custom stuff
        self._init_builtins()
        self._load_classes()

    def _bool_instance(self, value: bool) -> SolInstance:
        return self.true_instance if value else self.false_instance

    def _require_argc(self, selector: str, args: list[SolInstance], expected: int) -> None:
        if len(args) != expected:
            raise InterpreterError(ErrorCode.INT_DNU, f"Wrong arity for '{selector}'")

    def _require_integer(
        self, value: SolInstance, message: str = "Argument must be Integer"
    ) -> int:
        if not is_subclass_of(value.sol_class, "Integer"):
            raise InterpreterError(ErrorCode.INT_OTHER, message)
        if not isinstance(value._internal_value, int):
            raise InterpreterError(ErrorCode.INT_OTHER, message)
        return value._internal_value

    def _require_string(self, value: SolInstance, message: str = "Argument must be String") -> str:
        if not is_subclass_of(value.sol_class, "String"):
            raise InterpreterError(ErrorCode.INT_OTHER, message)
        if not isinstance(value._internal_value, str):
            raise InterpreterError(ErrorCode.INT_OTHER, message)
        return value._internal_value

    def _new_integer(self, value: int) -> SolInstance:
        instance = SolInstance(self.classes["Integer"])
        instance._internal_value = value
        return instance

    def _new_string(self, value: str) -> SolInstance:
        instance = SolInstance(self.classes["String"])
        instance._internal_value = value
        return instance

    def _decode_string_literal(self, raw: str) -> str:
        # weird manually parsing string escape sequences
        out: list[str] = []
        i = 0
        while i < len(raw):
            ch = raw[i]
            if ch != "\\":
                out.append(ch)
                i += 1
                continue

            if i + 1 >= len(raw):
                out.append("\\")
                break

            next_ch = raw[i + 1]
            if next_ch == "n":
                out.append("\n")
            elif next_ch == "\\":
                out.append("\\")
            elif next_ch == "'":
                out.append("'")
            else:
                out.append(next_ch)
            i += 2

        return "".join(out)

    def _init_builtins(self) -> None:
        # setting up all the standard types from the language description
        object_cls = SolClass("Object")
        integer_cls = SolClass("Integer", parent=object_cls)
        string_cls = SolClass("String", parent=object_cls)
        block_cls = SolClass("Block", parent=object_cls)
        true_cls = SolClass("True", parent=object_cls)
        false_cls = SolClass("False", parent=object_cls)
        nil_cls = SolClass("Nil", parent=object_cls)

        self.classes = {
            "Object": object_cls,
            "Integer": integer_cls,
            "String": string_cls,
            "Block": block_cls,
            "True": true_cls,
            "False": false_cls,
            "Nil": nil_cls,
        }

        self.nil_instance = SolInstance(nil_cls)
        self.true_instance = SolInstance(true_cls)
        self.false_instance = SolInstance(false_cls)
        self.global_env.define("nil", self.nil_instance)
        self.global_env.define("true", self.true_instance)
        self.global_env.define("false", self.false_instance)

        object_cls.methods["isNil"] = BuiltinMethod("isNil", obj_is_nil)
        object_cls.methods["isNumber"] = BuiltinMethod("isNumber", obj_is_number)
        object_cls.methods["isBoolean"] = BuiltinMethod("isBoolean", obj_is_boolean)
        object_cls.methods["isString"] = BuiltinMethod("isString", obj_is_string)
        object_cls.methods["isBlock"] = BuiltinMethod("isBlock", obj_is_block)
        object_cls.methods["asString"] = BuiltinMethod("asString", obj_as_string)
        object_cls.methods["identicalTo:"] = BuiltinMethod("identicalTo:", obj_identical_to)
        object_cls.methods["equalTo:"] = BuiltinMethod("equalTo:", obj_equal_to)

        integer_cls.methods["isNumber"] = BuiltinMethod("isNumber", int_is_number)
        integer_cls.methods["asString"] = BuiltinMethod("asString", int_as_string)
        integer_cls.methods["print"] = BuiltinMethod("print", int_print)
        integer_cls.methods["plus:"] = BuiltinMethod("plus:", int_plus)
        integer_cls.methods["minus:"] = BuiltinMethod("minus:", int_minus)
        integer_cls.methods["times:"] = BuiltinMethod("times:", int_times)
        integer_cls.methods["multiplyBy:"] = BuiltinMethod("multiplyBy:", int_times)
        integer_cls.methods["divBy:"] = BuiltinMethod("divBy:", int_div)
        integer_cls.methods["greaterThan:"] = BuiltinMethod("greaterThan:", int_gt)
        integer_cls.methods["lessThan:"] = BuiltinMethod("lessThan:", int_lt)
        integer_cls.methods["equalTo:"] = BuiltinMethod("equalTo:", int_equal)
        integer_cls.methods["timesRepeat:"] = BuiltinMethod("timesRepeat:", int_times_repeat)

        string_cls.methods["isString"] = BuiltinMethod("isString", str_is_string)
        string_cls.methods["print"] = BuiltinMethod("print", str_print)
        string_cls.methods["asString"] = BuiltinMethod("asString", str_as_string)
        string_cls.methods["concatenateWith:"] = BuiltinMethod("concatenateWith:", str_concat)
        string_cls.methods["length"] = BuiltinMethod("length", str_length)
        string_cls.methods["asInteger"] = BuiltinMethod("asInteger", str_as_integer)
        string_cls.methods["equalTo:"] = BuiltinMethod("equalTo:", str_equal)
        string_cls.methods["startsWith:endsBefore:"] = BuiltinMethod(
            "startsWith:endsBefore:", str_substring
        )

        block_cls.methods["isBlock"] = BuiltinMethod("isBlock", block_is_block)
        block_cls.methods["whileTrue:"] = BuiltinMethod("whileTrue:", block_while_true)

        nil_cls.methods["isNil"] = BuiltinMethod("isNil", nil_is_nil)
        nil_cls.methods["asString"] = BuiltinMethod("asString", nil_as_string)

        true_cls.methods["isBoolean"] = BuiltinMethod("isBoolean", bool_is_boolean)
        false_cls.methods["isBoolean"] = BuiltinMethod("isBoolean", bool_is_boolean)
        true_cls.methods["asString"] = BuiltinMethod("asString", true_as_string)
        false_cls.methods["asString"] = BuiltinMethod("asString", false_as_string)

        true_cls.methods["ifTrue:ifFalse:"] = BuiltinMethod(
            "ifTrue:ifFalse:", true_if_true_if_false
        )
        false_cls.methods["ifTrue:ifFalse:"] = BuiltinMethod(
            "ifTrue:ifFalse:", false_if_true_if_false
        )
        true_cls.methods["ifTrue:"] = BuiltinMethod("ifTrue:", true_if_true)
        false_cls.methods["ifTrue:"] = BuiltinMethod("ifTrue:", false_if_true)
        true_cls.methods["ifFalse:"] = BuiltinMethod("ifFalse:", true_if_false)
        false_cls.methods["ifFalse:"] = BuiltinMethod("ifFalse:", false_if_false)
        true_cls.methods["not"] = BuiltinMethod("not", true_not)
        false_cls.methods["not"] = BuiltinMethod("not", false_not)
        true_cls.methods["and:"] = BuiltinMethod("and:", true_and)
        false_cls.methods["and:"] = BuiltinMethod("and:", false_and)
        true_cls.methods["or:"] = BuiltinMethod("or:", true_or)
        false_cls.methods["or:"] = BuiltinMethod("or:", false_or)

    def _load_classes(self) -> None:
        for class_def in self.program.classes:
            if class_def.name in self.classes:
                raise InterpreterError(
                    ErrorCode.SEM_ERROR, f"Class '{class_def.name}' already exists"
                )
            self.classes[class_def.name] = SolClass(class_def.name)

        for class_def in self.program.classes:
            sol_class = self.classes[class_def.name]
            if class_def.parent not in self.classes:
                raise InterpreterError(
                    ErrorCode.SEM_UNDEF, f"Undefined parent class '{class_def.parent}'"
                )
            sol_class.parent = self.classes[class_def.parent]

            # Cyclic inheritance check
            current: SolClass | None = sol_class
            visited = set()
            while current is not None:
                if current.name in visited:
                    raise InterpreterError(
                        ErrorCode.SEM_ERROR,
                        f"Circular inheritance involving class '{current.name}'",
                    )
                visited.add(current.name)
                current = current.parent

            for method_def in class_def.methods:
                expected = method_def.selector.count(":")
                if expected != method_def.block.arity:
                    raise InterpreterError(
                        ErrorCode.SEM_ARITY,
                        f"Method '{method_def.selector}' arity mismatch",
                    )
                if method_def.selector in sol_class.methods:
                    raise InterpreterError(
                        ErrorCode.SEM_ERROR,
                        f"Method '{method_def.selector}' already defined "
                        f"in class '{sol_class.name}'",
                    )
                sol_class.methods[method_def.selector] = SolMethod(
                    method_def.selector,
                    method_def.block,
                    self.global_env,
                    sol_class,
                )

        self._check_ast()

    def _check_ast(self) -> None:
        for class_def in self.program.classes:
            for method_def in class_def.methods:
                self._check_block(method_def.block, set())

    def _check_block(self, block: Any, outer_params: set[str]) -> None:
        block_params = set()
        for p in block.parameters:
            if p.name in block_params:
                raise InterpreterError(
                    ErrorCode.SEM_ERROR, f"Duplicate parameter '{p.name}' in block"
                )
            if p.name in outer_params:
                raise InterpreterError(
                    ErrorCode.SEM_ERROR, f"Parameter '{p.name}' shadows an outer parameter"
                )
            block_params.add(p.name)

        all_params = outer_params | block_params

        for assign in block.assigns:
            if assign.target.name in all_params:
                raise InterpreterError(
                    ErrorCode.SEM_COLLISION,
                    f"Assignment to formal parameter '{assign.target.name}'",
                )
            self._check_expr(assign.expr, all_params)

    def _check_expr(self, expr: Any, all_params: set[str]) -> None:
        if expr.block is not None:
            self._check_block(expr.block, all_params)
        elif expr.send is not None:
            self._check_expr(expr.send.receiver, all_params)
            for arg in expr.send.args:
                self._check_expr(arg.expr, all_params)

            receiver = expr.send.receiver
            if receiver.literal is not None and receiver.literal.class_id == "class":
                class_name = receiver.literal.value
                if class_name not in self.classes:
                    raise InterpreterError(ErrorCode.SEM_UNDEF, f"Undefined class '{class_name}'")
                selector = expr.send.selector
                if selector not in ("new", "from:") and \
                not (class_name == "String" and selector == "read"):
                    raise InterpreterError(
                        ErrorCode.SEM_UNDEF,
                        f"Message '{selector}' not understood by class '{class_name}'"
                    )
        elif expr.literal is not None and expr.literal.class_id == "class":
            class_name = expr.literal.value
            if class_name not in self.classes:
                raise InterpreterError(ErrorCode.SEM_UNDEF, f"Undefined class '{class_name}'")

    def run(self) -> None:
        """Run the evaluator."""
        main_cls = self.classes.get("Main")
        if main_cls is None:
            raise InterpreterError(ErrorCode.SEM_MAIN, "Missing class Main")
        if main_cls.lookup_method("run") is None:
            raise InterpreterError(ErrorCode.SEM_MAIN, "Missing method Main>>run")

        main_instance = SolInstance(main_cls)
        main_instance.send_message("run", [], self, self.global_env)

    def eval_expr(self, expr: Expr, env: Environment) -> SolInstance:
        """Evaluate an expression."""
        if expr.literal is not None:
            return self.eval_literal(expr.literal)
        if expr.var is not None:
            return env.lookup(expr.var.name)
        if expr.block is not None:
            block_instance = SolInstance(self.classes["Block"])
            block_instance._internal_value = {"ast": expr.block, "env": env}
            return block_instance
        if expr.send is not None:
            return self.eval_send(expr.send, env)
        raise InterpreterError(ErrorCode.GENERAL_OTHER, "Invalid expression")

    def eval_literal(self, literal: Literal) -> SolInstance:
        """Evaluate a literal."""
        class_name = literal.class_id
        if class_name == "class":
            class_ref = SolInstance(self.classes["Object"])
            class_ref._internal_value = {"_is_class_ref": True, "class_name": literal.value}
            return class_ref

        if class_name == "Nil":
            return self.nil_instance
        if class_name == "True":
            return self.true_instance
        if class_name == "False":
            return self.false_instance
        if class_name == "Integer":
            try:
                value = int(literal.value)
            except ValueError as exc:
                raise InterpreterError(ErrorCode.INT_STRUCTURE, "Invalid integer literal") from exc
            return self._new_integer(value)
        if class_name == "String":
            return self._new_string(self._decode_string_literal(literal.value))

        raise InterpreterError(
            ErrorCode.INT_STRUCTURE, f"Unsupported literal class '{class_name}'"
        )

    def eval_send(self, send: Send, env: Environment) -> SolInstance:
        """Evaluate a send."""
        is_super_send = send.receiver.var is not None and send.receiver.var.name == "super"
        is_self_send = send.receiver.var is not None and send.receiver.var.name == "self"
        receiver = self.eval_expr(send.receiver, env)
        args = [self.eval_expr(arg.expr, env) for arg in send.args]

        if isinstance(receiver._internal_value, dict) and receiver._internal_value.get(
            "_is_class_ref"
        ):
            class_name = receiver._internal_value["class_name"]
            return self._dispatch_class_message(class_name, send.selector, args, env)

        lexical_cls = None
        start_cls = None
        if is_super_send or is_self_send:
            try:
                method_holder = env.lookup("_executing_method")
                method_obj = method_holder._internal_value
                if not isinstance(method_obj, SolMethod):
                    raise InterpreterError(ErrorCode.GENERAL_OTHER, "Invalid dispatch context")
                if is_super_send:
                    start_cls = method_obj.owner.parent
                    lexical_cls = method_obj.owner.parent
                    if start_cls is None:
                        raise InterpreterError(
                            ErrorCode.INT_DNU, f"No super method for '{send.selector}'"
                        )
                elif is_self_send:
                    lexical_cls = method_obj.owner
            except InterpreterError:
                pass

        return receiver.send_message(
            send.selector,
            args,
            self,
            env,
            start_search_cls=start_cls,
            lexical_cls_for_attr=lexical_cls,
        )

    def _dispatch_class_message(
        self,
        class_name: str,
        selector: str,
        args: list[SolInstance],
        env: Environment,
    ) -> SolInstance:
        target_cls = self.classes.get(class_name)
        if target_cls is None:
            raise InterpreterError(ErrorCode.SEM_UNDEF, f"Undefined class '{class_name}'")

        if selector == "new":
            return self._handle_class_new(class_name, target_cls, args, env)
        if selector == "from:":
            return self._handle_class_from(class_name, target_cls, args)
        if class_name == "String" and selector == "read":
            self._require_argc("read", args, 0)
            input_stream = self.input_io
            if input_stream is None:
                line = ""
            else:
                line = input_stream.readline()
                if line.endswith("\n"):
                    line = line[:-1]
            return self._new_string(line)

        raise InterpreterError(
            ErrorCode.INT_DNU, f"Message '{selector}' not understood by class '{class_name}'"
        )

    def _handle_class_new(
        self, class_name: str, target_cls: SolClass, args: list[SolInstance], env: Environment
    ) -> SolInstance:
        self._require_argc("new", args, 0)
        if class_name == "Nil":
            return self.nil_instance
        if class_name == "True":
            return self.true_instance
        if class_name == "False":
            return self.false_instance
        if class_name == "Block":
            block = SolInstance(target_cls)
            block._internal_value = {"ast": None, "env": env}
            return block
        instance = SolInstance(target_cls)
        if is_subclass_of(target_cls, "Integer"):
            instance._internal_value = 0
        elif is_subclass_of(target_cls, "String"):
            instance._internal_value = ""
        return instance

    def _handle_class_from(
        self, class_name: str, target_cls: SolClass, args: list[SolInstance]
    ) -> SolInstance:
        self._require_argc("from:", args, 1)
        source = args[0]
        if class_name == "Nil":
            return self.nil_instance
        if class_name == "True":
            return self.true_instance if source is self.true_instance else self.false_instance
        if class_name == "False":
            return self.false_instance if source is self.false_instance else self.true_instance
        instance = SolInstance(target_cls)
        if is_subclass_of(target_cls, "Integer"):
            return self._handle_class_from_integer(instance, source)
        if is_subclass_of(target_cls, "String"):
            return self._handle_class_from_string(instance, source)
        if not is_subclass_of(source.sol_class, "Object"):
            raise InterpreterError(ErrorCode.INT_INVALID_ARG, "Incompatible argument for from:")
        instance.attributes = dict(source.attributes)
        return instance

    def _handle_class_from_integer(
        self, instance: SolInstance, source: SolInstance
    ) -> SolInstance:
        if is_subclass_of(source.sol_class, "Integer") and isinstance(source._internal_value, int):
            instance._internal_value = source._internal_value
        elif is_subclass_of(source.sol_class, "String") and isinstance(
            source._internal_value, str
        ):
            try:
                instance._internal_value = int(source._internal_value)
            except ValueError as exc:
                raise InterpreterError(
                    ErrorCode.INT_INVALID_ARG, "Cannot convert string to integer"
                ) from exc
        else:
            raise InterpreterError(
                ErrorCode.INT_INVALID_ARG, "Incompatible argument for Integer from:"
            )
        instance.attributes = dict(source.attributes)
        return instance

    def _handle_class_from_string(self, instance: SolInstance, source: SolInstance) -> SolInstance:
        if not is_subclass_of(source.sol_class, "String") or not isinstance(
            source._internal_value, str
        ):
            raise InterpreterError(
                ErrorCode.INT_INVALID_ARG, "Incompatible argument for String from:"
            )
        instance._internal_value = source._internal_value
        instance.attributes = dict(source.attributes)
        return instance

    def eval_block_body(self, block: Block, env: Environment) -> SolInstance:
        """Evaluate block body."""
        last = self.nil_instance

        for assign in block.assigns:
            value = self.eval_expr(assign.expr, env)
            if not env.assign(assign.target.name, value):
                env.define(assign.target.name, value)
            last = value

        return last
