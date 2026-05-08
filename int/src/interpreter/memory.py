"""Memory module."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from interpreter.evaluator import Evaluator

from interpreter.error_codes import ErrorCode
from interpreter.exceptions import InterpreterError


class SolClass:
    """SolClass."""

    # my implementation of Sol class with inheritance
    def __init__(self, name: str, parent: SolClass | None = None):
        self.name = name
        self.parent = parent
        self.methods: dict[str, SolMethod | BuiltinMethod] = {}

    # look up method by name, going up the parent chain
    def lookup_method(self, selector: str) -> SolMethod | BuiltinMethod | None:
        """Lookup method."""
        """Lookup method."""
        current: SolClass | None = self
        while current is not None:
            method = current.methods.get(selector)
            if method is not None:
                return method
            current = current.parent
        return None


class Environment:
    """Environment."""

    # keeps track of variables and parameters in current scope
    def __init__(self, parent: Environment | None = None):
        self.parent = parent
        self.variables: dict[str, SolInstance] = {}
        self.parameters: set[str] = set()

    # helper to save a parameter
    def define_parameter(self, name: str, value: SolInstance) -> None:
        """Define parameter."""
        self.variables[name] = value
        self.parameters.add(name)

    def define(self, name: str, value: SolInstance) -> None:
        """Define."""
        self.variables[name] = value

    def assign(self, name: str, value: SolInstance) -> bool:
        """Assign."""
        if name in self.parameters:
            raise InterpreterError(ErrorCode.SEM_COLLISION, f"Cannot assign to parameter '{name}'")
        if name in self.variables:
            self.variables[name] = value
            return True
        if self.parent is not None:
            return self.parent.assign(name, value)
        return False

    def lookup(self, name: str) -> SolInstance:
        """Lookup."""
        if name in self.variables:
            return self.variables[name]
        if self.parent is not None:
            return self.parent.lookup(name)
        raise InterpreterError(ErrorCode.SEM_UNDEF, f"Undefined variable '{name}'")


class SolInstance:
    """SolInstance."""

    # every object needs to know its class and own attributes
    def __init__(self, sol_class: SolClass):
        self.sol_class = sol_class
        self.attributes: dict[str, SolInstance] = {}
        self._internal_value: Any = None

    def _lookup_method_upwards(
        self,
        selector: str,
        start_search_cls: SolClass | None = None,
    ) -> SolMethod | BuiltinMethod | None:
        start_cls = start_search_cls if start_search_cls is not None else self.sol_class
        current: SolClass | None = start_cls
        while current is not None:
            method = current.methods.get(selector)
            if method is not None:
                return method
            current = current.parent
        return None

    def send_message(
        self,
        selector: str,
        args: list[SolInstance],
        evaluator: Evaluator,
        context_env: Environment,
        start_search_cls: SolClass | None = None,
        lexical_cls_for_attr: SolClass | None = None,
    ) -> SolInstance:
        """Send a message."""
        if self.sol_class.name == "Block" and selector.startswith("value"):
            block_data = self._internal_value
            if not isinstance(block_data, dict):
                raise InterpreterError(ErrorCode.INT_DNU, f"Message '{selector}' not understood")

            block_ast = block_data.get("ast")
            closure_env = block_data.get("env")
            if closure_env is None:
                raise InterpreterError(
                    ErrorCode.GENERAL_OTHER, "Invalid block closure environment"
                )

            if block_ast is None:
                if len(args) != 0:
                    raise InterpreterError(ErrorCode.INT_DNU, "Block arity mismatch")
                return evaluator.nil_instance

            if len(args) != block_ast.arity:
                raise InterpreterError(ErrorCode.INT_DNU, "Block arity mismatch")

            run_env = Environment(parent=closure_env)
            for param, arg_value in zip(block_ast.parameters, args, strict=False):
                run_env.define_parameter(param.name, arg_value)

            return evaluator.eval_block_body(block_ast, run_env)

        method = self._lookup_method_upwards(selector, start_search_cls=start_search_cls)
        if method is not None:
            return method.invoke(self, args, evaluator, context_env)

        if len(args) == 0:
            if selector in self.attributes:
                return self.attributes[selector]
            raise InterpreterError(ErrorCode.INT_DNU, f"Message '{selector}' not understood")

        # handling attribute assignment like "attrName:"
        if len(args) == 1 and selector.endswith(":"):
            attr_name = selector[:-1]

            # shouldn't be able to add attributes to strings, ints etc
            if self.sol_class.name in [
                "Integer",
                "String",
                "Block",
                "True",
                "False",
                "Nil",
                "Class",
            ]:
                raise InterpreterError(
                    ErrorCode.INT_DNU,
                    f"Cannot add attribute to predefined class {self.sol_class.name}",
                )

            # need to check collision depending on lexical class
            check_cls = (
                lexical_cls_for_attr if lexical_cls_for_attr is not None else self.sol_class
            )
            if check_cls.lookup_method(attr_name) is not None:
                raise InterpreterError(
                    ErrorCode.INT_INST_ATTR,
                    f"Cannot create attribute '{attr_name}' colliding with method",
                )

            # finally save the attribute
            self.attributes[attr_name] = args[0]
            return self

        raise InterpreterError(ErrorCode.INT_DNU, f"Message '{selector}' not understood")


class SolMethod:
    """SolMethod."""

    # method containing parsed block, and its lexical environment!
    def __init__(self, selector: str, block_node: Any, env_closure: Environment, owner: SolClass):
        self.selector = selector
        self.block_node = block_node
        self.env_closure = env_closure
        self.owner = owner

    # calls the method and runs the ast block
    def invoke(
        self,
        receiver: SolInstance,
        args: list[SolInstance],
        evaluator: Evaluator,
        invoke_env: Environment,
    ) -> SolInstance:
        """Invoke method."""
        if len(args) != len(self.block_node.parameters):
            raise InterpreterError(ErrorCode.INT_DNU, "Method arity mismatch")

        method_env = Environment(parent=self.env_closure)
        method_env.define_parameter("self", receiver)
        method_env.define_parameter("super", receiver)

        current_method = SolInstance(evaluator.classes["Object"])
        current_method._internal_value = self
        method_env.define("_executing_method", current_method)

        for param, arg_value in zip(self.block_node.parameters, args, strict=False):
            method_env.define_parameter(param.name, arg_value)

        return evaluator.eval_block_body(self.block_node, method_env)


class BuiltinMethod:
    """BuiltinMethod."""

    def __init__(
        self,
        selector: str,
        func: Callable[[SolInstance, list[SolInstance], Evaluator], SolInstance],
    ):
        self.selector = selector
        self.func = func

    def invoke(
        self,
        receiver: SolInstance,
        args: list[SolInstance],
        evaluator: Evaluator,
        invoke_env: Environment,
    ) -> SolInstance:
        """Invoke built-in method."""
        return self.func(receiver, args, evaluator)
