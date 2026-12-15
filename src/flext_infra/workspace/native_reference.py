"""Static observations of native imports; never reconstruct class factories.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import itertools
import marshal
import sys
from base64 import b64encode
from collections import deque
from collections.abc import (
    Callable,
    Generator,
    Iterable,
    Mapping,
    MutableMapping,
    Sequence,
)
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import Field, fields
from dis import Instruction, get_instructions
from functools import partial
from gc import get_referents
from importlib.abc import InspectLoader
from importlib.machinery import ExtensionFileLoader, FrozenImporter, ModuleSpec
from inspect import CO_NEWLOCALS, CO_OPTIMIZED
from json import dumps
from math import isnan
from operator import itemgetter
from pathlib import Path
from types import (
    BuiltinFunctionType,
    CellType,
    ClassMethodDescriptorType,
    CodeType,
    FunctionType,
    GenericAlias,
    GetSetDescriptorType,
    MappingProxyType,
    MemberDescriptorType,
    MethodDescriptorType,
    MethodType,
    MethodWrapperType,
    ModuleType,
    UnionType,
    WrapperDescriptorType,
)
from typing import ClassVar, ForwardRef, Literal, TypeGuard, cast, overload
from weakref import ReferenceType

from flext_infra import c, m, p, r, t, u
from flext_infra.workspace import FlextInfraWorkspaceEnvironmentProvenance


class FlextInfraWorkspaceNativeReference:
    """Observe code and binding topology without evaluating authored expressions."""

    _compilation_facts: ClassVar[ContextVar[t.Infra.NativeInvocationFacts | None]] = (
        ContextVar("native_compilation_facts", default=None)
    )

    @classmethod
    @contextmanager
    def compilation_scope(cls) -> Generator[None]:
        """Share immutable compilation facts for one enclosing invocation.

        Nested consumers reuse class facts and instructions for exact, strongly
        retained code identities. No namespace, receipt or authority verdict is
        retained. Physical source reads and runtime observations stay uncached;
        standalone captures keep their own instruction cache.

        Yields:
            Control with invocation-local compiler facts available.

        """
        if (
            ContextVar[t.Infra.NativeInvocationFacts | None].get(cls._compilation_facts)
            is not None
        ):
            yield
            return
        token = ContextVar[t.Infra.NativeInvocationFacts | None].set(
            cls._compilation_facts, ({}, {})
        )
        try:
            yield
        finally:
            ContextVar[t.Infra.NativeInvocationFacts | None].reset(
                cls._compilation_facts, token
            )

    @staticmethod
    def _code_units(
        root: t.Infra.NativeCode,
    ) -> tuple[t.Infra.NativeCode, ...]:
        """Collect the native compiler's nested code units without executing them.

        Returns:
            The root and every nested native code unit.

        """
        pending = [root]
        units: list[t.Infra.NativeCode] = []
        while pending:
            current = pending.pop()
            units.append(current)
            pending.extend(
                value
                for value in FlextInfraWorkspaceNativeReference._native_code_constants(
                    current
                )
                if FlextInfraWorkspaceNativeReference._is_native(value, CodeType)
            )
        return tuple(units)

    @staticmethod
    def _instructions(
        code: t.Infra.NativeCode,
        cache: t.Infra.NativeInstructionFacts,
    ) -> tuple[Instruction, ...]:
        """Decode each exact immutable code object once within its owning scope.

        Returns:
            Instructions for the exact, strongly retained native code identity.

        """
        captured = cache.get(id(code))
        if captured is not None and captured[0] is code:
            return captured[1]
        instructions = tuple(get_instructions(code))
        cache[id(code)] = (code, instructions)
        return instructions

    @classmethod
    def _compile_class_declarations(
        cls,
        content: bytes,
        filename: str,
        optimize: int,
    ) -> t.Infra.NativeClassDeclarations:
        """Compile immutable class store facts without executing source.

        Returns:
            Qualified class names with their source lines and declared stores.

        """
        root = compile(content, filename, "exec", dont_inherit=True, optimize=optimize)
        indexed: dict[str, list[tuple[int, frozenset[str]]]] = {}
        for unit in cls._code_units(root):
            if unit is not root and not unit.co_flags & (CO_NEWLOCALS | CO_OPTIMIZED):
                stores = frozenset(
                    instruction.argval
                    for instruction in get_instructions(unit)
                    if instruction.opname == c.Infra.OpCode.STORE_NAME
                    and isinstance(instruction.argval, str)
                )
                indexed.setdefault(unit.co_qualname, []).append((
                    unit.co_firstlineno,
                    stores,
                ))
        return MappingProxyType({
            name: tuple(declarations) for name, declarations in indexed.items()
        })

    @classmethod
    def _declared_class_names(
        cls,
        supplier: str,
        qualname: str,
        namespace: Mapping[str, t.Infra.NativeOperand],
        context: p.Infra.NativeObservationContext,
    ) -> p.Result[tuple[frozenset[str], ...]]:
        """Separate authored class bindings from a metaclass's operational outputs.

        The physical path is the supplier origin already elected in this capture;
        staging relocation applies only to emitted evidence.

        Returns:
            Zero or one authored store sets, or the source admission failure.

        """
        path = context.origins[supplier]
        if path.suffix != c.Infra.EXT_PYTHON:
            return r.ok(())
        if path not in context.compiled:
            before = u.Cli.atomic_read_binary_file_state(path, required=True).unwrap()
            if before.content is None:
                return r[tuple[frozenset[str], ...]].fail(
                    f"native class declaration source is absent: {path}"
                )
            key = (before.content, str(path), sys.flags.optimize)
            scope = ContextVar[t.Infra.NativeInvocationFacts | None].get(
                cls._compilation_facts
            )
            facts = scope[0] if scope is not None else None
            declarations = facts.get(key) if facts is not None else None
            if declarations is None:
                declarations = cls._compile_class_declarations(*key)
                if facts is not None:
                    facts[key] = declarations
            after = u.Cli.atomic_read_binary_file_state(path, required=True).unwrap()
            if before != after:
                return r[tuple[frozenset[str], ...]].fail(
                    f"native class declaration source changed: {path}"
                )
            context.compiled[path] = declarations
        candidates = context.compiled[path].get(qualname, ())
        if len(candidates) > 1:
            candidates = tuple(
                declaration
                for declaration in candidates
                if declaration[0] == namespace.get("__firstlineno__")
            )
            if len(candidates) != 1:
                return r[tuple[frozenset[str], ...]].fail(
                    f"native class declaration is ambiguous: {supplier}::{qualname}"
                )
        # Factory-created classes retain their existing complete native
        # payload and generated-code/declaration provenance.
        return r.ok(tuple(names for _, names in candidates[:1]))

    @staticmethod
    def _binding_function(
        member: t.Infra.NativeOperand,
    ) -> FunctionType | None:
        """Unwrap one namespace member to its function, or ``None``.

        Returns:
            The function behind a plain/class/static method binding or a raw
            function, else ``None``.

        """
        if FlextInfraWorkspaceNativeReference._is_function_binding(member):
            function = member.__func__
        elif FlextInfraWorkspaceNativeReference._is_native(member, FunctionType):
            function = member
        else:
            return None
        return (
            function
            if FlextInfraWorkspaceNativeReference._is_native(function, FunctionType)
            else None
        )

    @staticmethod
    def _class_method_receiver(
        member: t.Infra.NativeOperand,
        function: FunctionType,
    ) -> str | None:
        """Return the ``cls`` variable name of a class method with parameters.

        Returns:
            The first argument name of a non-empty class method, else ``None``.

        """
        if not FlextInfraWorkspaceNativeReference._native_type(member, classmethod):
            return None
        return function.__code__.co_varnames[0]

    @staticmethod
    def _fast_stores_touch_receiver(
        instructions: Sequence[Instruction],
        receiver: str,
    ) -> bool:
        """Whether any fast-store or fast-delete names the ``cls`` receiver.

        Returns:
            Whether the receiver binding is written, directly or as a tuple
            member.

        """
        return any(
            (
                instruction.opname.startswith(c.Infra.OpCode.STORE_FAST)
                or instruction.opname == c.Infra.OpCode.DELETE_FAST
            )
            and (
                instruction.argval == receiver
                or (
                    FlextInfraWorkspaceNativeReference._is_operand_tuple(
                        instruction.argval
                    )
                    and receiver in instruction.argval
                )
            )
            for instruction in instructions
        )

    @staticmethod
    def _global_receiver_facts(
        instructions: Sequence[Instruction],
        function: FunctionType,
        owner: t.Infra.NativeOperand,
    ) -> tuple[frozenset[str], frozenset[str]]:
        """Split loaded globals into the owner receiver and rebound names.

        Returns:
            The names loading the exact owner and the globals the function
            rebinds or deletes.

        """
        global_receivers = frozenset(
            instruction.argval
            for instruction in instructions
            if instruction.opname == c.Infra.OpCode.LOAD_GLOBAL
            and isinstance(instruction.argval, str)
            and function.__globals__.get(instruction.argval) is owner
        )
        rebound_globals = frozenset(
            instruction.argval
            for instruction in instructions
            if instruction.opname in {"STORE_GLOBAL", "DELETE_GLOBAL"}
        )
        return global_receivers, rebound_globals

    @staticmethod
    def _loads_receiver(
        instruction: Instruction,
        receiver: str | None,
        global_receivers: frozenset[str],
        rebound_globals: frozenset[str],
    ) -> bool:
        """Whether one instruction loads the receiver this store writes through.

        Returns:
            Whether a fast or global load names the receiver immediately
            before an attribute store.

        """
        if receiver is not None:
            if instruction.opname == c.Infra.OpCode.LOAD_FAST and (
                instruction.argval == receiver
            ):
                return True
            if instruction.opname == c.Infra.OpCode.LOAD_FAST_LOAD_FAST and (
                FlextInfraWorkspaceNativeReference._is_operand_tuple(instruction.argval)
                and instruction.argval[-1] == receiver
            ):
                return True
        return (
            instruction.opname == c.Infra.OpCode.LOAD_GLOBAL
            and instruction.argval in global_receivers - rebound_globals
        )

    @classmethod
    def _declared_attr_stores(
        cls,
        instructions: Sequence[Instruction],
        declarations: frozenset[str],
        receiver: str | None,
        receiver_facts: tuple[frozenset[str], frozenset[str]],
    ) -> frozenset[str]:
        """Collect declared fields stored through the proven receiver.

        Returns:
            The declared names of ``STORE_ATTR`` writes preceded by a
            receiver load.

        """
        global_receivers, rebound_globals = receiver_facts
        return frozenset(
            instruction.argval
            for previous, instruction in itertools.pairwise(instructions)
            if instruction.opname == c.Infra.OpCode.STORE_ATTR
            and isinstance(instruction.argval, str)
            and instruction.argval in declarations
            and cls._loads_receiver(
                previous, receiver, global_receivers, rebound_globals
            )
        )

    @staticmethod
    def _augmented_attr_stores(
        instructions: Sequence[Instruction],
        declarations: frozenset[str],
        global_receivers: frozenset[str],
        rebound_globals: frozenset[str],
    ) -> frozenset[str]:
        """Collect declared fields written by augmented global assignment.

        ``Owner.field += value`` loads the global receiver, copies it to read
        the field, and swaps it back under the result before storing.

        Returns:
            The declared names of swap-backed ``STORE_ATTR`` writes.

        """
        receivers = global_receivers - rebound_globals
        reads: set[str] = set()
        writes: set[str] = set()
        for index, instruction in enumerate(instructions[2:], start=2):
            if not isinstance(instruction.argval, str):
                continue
            previous = instructions[index - 1]
            if (
                instruction.opname == c.Infra.OpCode.LOAD_ATTR
                and previous.opname == c.Infra.OpCode.COPY
                and instructions[index - 2].opname == c.Infra.OpCode.LOAD_GLOBAL
                and instructions[index - 2].argval in receivers
            ):
                reads.add(instruction.argval)
            elif (
                instruction.opname == c.Infra.OpCode.STORE_ATTR
                and previous.opname == c.Infra.OpCode.SWAP
                and instruction.argval in declarations
                and instruction.argval in reads
            ):
                writes.add(instruction.argval)
        return frozenset(writes)

    @classmethod
    def _classified_writer(
        cls,
        member_facts: tuple[str | None, t.Infra.NativeOperand, FunctionType],
        state_facts: tuple[
            t.Infra.NativeOperand, frozenset[str], t.Infra.NativeInstructionFacts
        ],
    ) -> tuple[str, p.AttributeProbe, frozenset[str]] | None:
        """Prove one member's state writes through the exact native receiver.

        Args:
            member_facts: The member name, operand and unwrapped function.
            state_facts: The owning class, declared fields and the
                instruction cache.

        Returns:
            The writer binding and declared fields it modifies, or ``None``
            when the member provably writes no declared state.

        """
        name, member, function = member_facts
        owner, declarations, instruction_cache = state_facts
        if not declarations.intersection(function.__code__.co_names):
            return None
        if cls._native_type(member, classmethod) and not function.__code__.co_argcount:
            return None
        receiver = cls._class_method_receiver(member, function)
        instructions = cls._instructions(function.__code__, instruction_cache)
        if receiver is not None and cls._fast_stores_touch_receiver(
            instructions, receiver
        ):
            return None
        receiver_facts = cls._global_receiver_facts(instructions, function, owner)
        fields = cls._declared_attr_stores(
            instructions, declarations, receiver, receiver_facts
        ) | cls._augmented_attr_stores(instructions, declarations, *receiver_facts)
        if not fields:
            return None
        symbol = cls._symbol(function) if name is None else name
        return (symbol, member, fields)

    @classmethod
    def _class_state_writers(
        cls,
        owner: t.Infra.NativeOperand,
        namespace: Mapping[str, t.Infra.NativeOperand],
        declarations: frozenset[str],
        instruction_cache: t.Infra.NativeInstructionFacts,
        supplier_functions: Sequence[t.Infra.NativeOperand],
    ) -> tuple[tuple[str, p.AttributeProbe, frozenset[str]], ...]:
        """Prove state writes through the exact native class or global receiver.

        Returns:
            Authenticated writer bindings and the declared fields they modify.

        """
        own_functions = {
            id(member.__func__ if cls._is_function_binding(member) else member)
            for member in namespace.values()
        }
        # Supplier functions are unwrapped: only an exact global receiver can
        # prove an external write, never another class's ``cls`` parameter.
        members = (
            *sorted(namespace.items()),
            *(
                (None, function)
                for function in supplier_functions
                if cls._is_native(function, FunctionType)
                and id(function) not in own_functions
            ),
        )
        writers: list[tuple[str, p.AttributeProbe, frozenset[str]]] = []
        supplier_writers: list[tuple[str, p.AttributeProbe, frozenset[str]]] = []
        for name, member in members:
            function = cls._binding_function(member)
            if function is None:
                continue
            writer = cls._classified_writer(
                (name, member, function),
                (owner, declarations, instruction_cache),
            )
            if writer is None:
                continue
            if name is None:
                supplier_writers.append(writer)
            else:
                writers.append(writer)
        return (*writers, *sorted(supplier_writers, key=itemgetter(0)))

    @classmethod
    def _native_callable_instance(cls, value: t.Infra.NativeOperand) -> bool:
        """Recognize a registered native callable object through its call slot.

        Returns:
            Whether the supplier registers the exact native callable type.

        """
        native = type(value)
        namespace = cls._class_namespace(native)
        descriptor = namespace.get("__call__")
        if (
            not cls._is_descriptor(descriptor)
            or not (
                cls._is_native(descriptor, MethodDescriptorType)
                or cls._is_native(descriptor, WrapperDescriptorType)
            )
            or descriptor.__objclass__ is not native
            or "__name__" in namespace
        ):
            return False
        supplier = cls._native_type_supplier(native)
        return supplier is not None and any(
            registered is native for registered in vars(supplier[1]).values()
        )

    @classmethod
    def _native_type_supplier(
        cls, native: t.Infra.NativeType
    ) -> tuple[str, ModuleType] | None:
        """Resolve native type metadata through the actual module registry.

        Returns:
            Its exact string/module registration or no native registration.

        """
        name = cls._type_attr("__module__", native, type(native))
        if cls._is_native(name, str):
            module = sys.modules.get(name)
            if type(module) is ModuleType:
                return name, module
        return None

    @classmethod
    def _python_callable_instance(cls, value: t.Infra.NativeOperand) -> bool:
        """Recognize authored call behavior separately from function metadata.

        Returns:
            Whether an authored function supplies the native call slot.

        """
        return any(
            type(cls._class_namespace(owner).get("__call__")) is FunctionType
            for owner in vars(type)["__mro__"].__get__(type(value), type(type(value)))
        )

    @classmethod
    def _function_chain(
        cls,
        value: t.Infra.NativeOperand | None,
    ) -> tuple[FunctionType, ...]:
        """Read a slot function and its raw wrapped functions without hooks.

        Returns:
            The slot function followed by every raw ``__wrapped__`` function.

        Raises:
            TypeError: A wrapper has foreign callable or dictionary storage.
            ValueError: The raw wrapper chain is cyclic or retains another inner.

        """
        if cls._is_function_binding(value):
            value = value.__func__
        functions: list[FunctionType] = []
        seen: set[int] = set()
        while cls._is_native(value, FunctionType):
            if id(value) in seen:
                msg = "generated receiver function wrapper chain is cyclic"
                raise ValueError(msg)
            seen.add(id(value))
            functions.append(value)
            attributes = vars(value)
            if not cls._is_operand_mapping(attributes) or any(
                type(key) is not str for key in attributes
            ):
                msg = (
                    "native function metadata requires an exact string-keyed dictionary"
                )
                raise TypeError(msg)
            inner = attributes.get("__wrapped__")
            if inner is None:
                break
            if not cls._is_native(inner, FunctionType):
                msg = "generated receiver wrapper has foreign callable storage"
                raise TypeError(msg)
            cells = cls._function_cells(value)
            if (
                "user_function" in cells
                and cells["user_function"].cell_contents is not inner
            ):
                msg = "generated receiver wrapper does not retain its raw inner"
                raise ValueError(msg)
            value = inner
        return tuple(functions)

    @staticmethod
    def _function_cells(
        value: FunctionType,
    ) -> dict[str, CellType]:
        """Read exact interpreter closure cells without accessing their payloads.

        Returns:
            The original native cell for every declared free variable.

        Raises:
            TypeError: Closure storage or a cell has a foreign native type.

        """
        closure = value.__closure__
        if closure is None:
            closure = ()
        elif type(closure) is not tuple:
            msg = "native function has foreign closure storage"
            raise TypeError(msg)
        if any(type(cell) is not CellType for cell in closure):
            msg = "native function has a foreign closure cell"
            raise TypeError(msg)
        return dict(zip(value.__code__.co_freevars, closure, strict=True))

    @classmethod
    def _remember_generated_descriptors(
        cls,
        owner: p.AttributeProbe,
        supplier: str,
        owners: MutableMapping[int, tuple[str, str, p.AttributeProbe | None]],
    ) -> None:
        """Keep the actual class receiver while traversing native wrappers."""
        for attribute, descriptor in cls._class_namespace(owner).items():
            for function in cls._function_chain(descriptor):
                if function.__code__.co_filename.startswith(
                    "<"
                ) and not function.__code__.co_filename.startswith("<frozen "):
                    owners[id(function)] = (supplier, attribute, owner)

    @classmethod
    def _python_storage_class(cls, native: t.Infra.NativeType) -> bool:
        """Require Python storage to cover every non-object ancestry payload.

        Returns:
            Whether every ancestor exposes only admitted Python instance storage.

        """
        return cls._python_storage_owners(
            vars(type)["__mro__"].__get__(native, type(native))
        )

    @classmethod
    def _python_storage_owners(cls, owners: Sequence[t.Infra.NativeType]) -> bool:
        """Reject native payloads within the selected raw ancestry owners.

        Returns:
            Whether the selected owners contain no unproved native payload.

        """
        for ancestor in owners:
            if ancestor is object:
                continue
            for name, descriptor in cls._class_namespace(ancestor).items():
                if cls._native_payload_descriptor(ancestor, name, descriptor):
                    return False
        return True

    @classmethod
    def _native_payload_descriptor(
        cls,
        ancestor: t.Infra.NativeType,
        name: str,
        descriptor: t.Infra.NativeOperand,
    ) -> bool:
        """Elect a native owner slot that implies non-Python instance payload.

        Returns:
            Whether the original ancestry check rejects this exact native slot.

        """
        if cls._is_descriptor(descriptor):
            if cls._is_native(descriptor, MemberDescriptorType):
                return False
            return descriptor.__objclass__ is ancestor and not (
                cls._is_native(descriptor, GetSetDescriptorType)
                and name in {"__dict__", "__weakref__"}
            )
        return (
            cls._is_native(descriptor, BuiltinFunctionType)
            and descriptor.__self__ is ancestor
        )

    @classmethod
    def _native_mapping_proxy_backing(cls, value: p.AttributeProbe) -> p.AttributeProbe:
        """Read the sole exact-dict backing of the CPython mapping proxy.

        Returns:
            The single interpreter-owned dictionary backing the proxy.

        Raises:
            ValueError: The proxy or interpreter traversal lacks its native proof.

        """
        if type(value) is not MappingProxyType or MappingProxyType is not type(
            vars(type)
        ):
            msg = "mapping proxy has no admitted interpreter type"
            raise ValueError(msg)
        elected = FlextInfraWorkspaceEnvironmentProvenance.module_source("gc").unwrap()
        supplier = sys.modules.get("gc")
        if (
            elected != Path(sys.executable).resolve()
            or sys.implementation.name != "cpython"
            or type(supplier) is not ModuleType
            or vars(supplier).get("get_referents") is not get_referents
            or type(get_referents) is not BuiltinFunctionType
        ):
            msg = "mapping proxy storage has no admitted interpreter traversal"
            raise ValueError(msg)
        if (
            not cls._native_text(get_referents.__module__, "gc")
            or not cls._native_text(get_referents.__name__, "get_referents")
            or get_referents.__self__ is not supplier
        ):
            msg = "mapping proxy storage has no admitted interpreter traversal"
            raise ValueError(msg)
        # CPython's exact proxy traverses only its backing mapping pointer.
        references = get_referents(value)
        if len(references) != 1 or type(references[0]) is not dict:
            msg = "native mapping proxy requires one exact dict backing"
            raise ValueError(msg)
        return references[0]

    @classmethod
    def _instance_storage(
        cls,
        value: p.AttributeProbe,
    ) -> Sequence[tuple[str, bool, p.AttributeProbe | None]]:
        """Read interpreter-owned instance dictionaries and declared member slots.

        Returns:
            Ordered native storage identities, presence and retained values.

        """
        native = type(value)
        ancestry = vars(type)["__mro__"].__get__(native, type(native))
        result: list[tuple[str, bool, p.AttributeProbe | None]] = []
        for index, owner in enumerate(ancestry):
            for name, descriptor in sorted(cls._class_namespace(owner).items()):
                if (
                    not (
                        cls._is_native(descriptor, MemberDescriptorType)
                        or (
                            name == "__dict__"
                            and cls._is_native(descriptor, GetSetDescriptorType)
                        )
                    )
                    or descriptor.__objclass__ is not owner
                ):
                    continue
                if index and cls._is_native(descriptor, MemberDescriptorType):
                    present, stored = cls._inherited_member_state(
                        value, owner, name, descriptor, ancestry[index - 1]
                    )
                else:
                    # A first-MRO unset slot retains its original native failure.
                    present, stored = True, descriptor.__get__(value, native)
                result.append((f"{cls._symbol(owner)}::{name}", present, stored))
        return tuple(result)

    @classmethod
    def _inherited_member_state(
        cls,
        value: p.AttributeProbe,
        owner: t.Infra.NativeType,
        name: str,
        descriptor: p.AttributeProbe,
        predecessor: t.Infra.NativeType,
    ) -> tuple[bool, p.AttributeProbe | None]:
        """Use native super lookup to retain inherited-slot presence as data.

        Returns:
            The inherited slot's native presence and retained value.

        Raises:
            ValueError: The inherited descriptor or lookup context is not proved.

        """
        native = type(value)
        ancestry = vars(type)["__mro__"].__get__(native, type(native))
        index = next(
            position for position, ancestor in enumerate(ancestry) if ancestor is owner
        )
        if (
            not index
            or ancestry[index - 1] is not predecessor
            or name == "__class__"
            or not cls._is_native(descriptor, MemberDescriptorType)
        ):
            msg = "native optional slot has no exact inherited descriptor"
            raise ValueError(msg)
        if (
            descriptor.__objclass__ is not owner
            or cls._class_namespace(owner).get(name) is not descriptor
        ):
            msg = "native optional slot has no exact inherited descriptor"
            raise ValueError(msg)
        builtins = sys.modules.get("builtins")
        elected = FlextInfraWorkspaceEnvironmentProvenance.module_source(
            "builtins"
        ).unwrap()
        if (
            type(builtins) is not ModuleType
            or elected != Path(sys.executable).resolve()
            or sys.implementation.name != "cpython"
        ):
            msg = "native optional slot has no elected interpreter"
            raise ValueError(msg)
        getter = vars(builtins).get("getattr")
        super_type = vars(builtins).get("super")
        if (
            type(getter) is not BuiltinFunctionType
            or getter.__self__ is not builtins
            or not cls._native_text(getter.__module__, "builtins")
            or not cls._native_text(getter.__name__, "getattr")
            or not cls._is_class(super_type)
        ):
            msg = "native optional slot lookup bindings differ"
            raise ValueError(msg)
        if type(super_type) is not type:
            msg = "native optional slot lookup bindings differ"
            raise ValueError(msg)
        namespace = cls._class_namespace(super_type)
        constructor = namespace.get("__new__")
        accessor = namespace.get("__getattribute__")
        if (
            not cls._native_text(
                vars(type)["__module__"].__get__(super_type, type), "builtins"
            )
            or not cls._native_text(
                vars(type)["__name__"].__get__(super_type, type), "super"
            )
            or not cls._is_native(constructor, BuiltinFunctionType)
            or constructor.__self__ is not super_type
        ):
            msg = "native optional slot lacks the interpreter super implementation"
            raise ValueError(msg)
        if (
            not cls._is_native(accessor, WrapperDescriptorType)
            or accessor.__objclass__ is not super_type
        ):
            msg = "native optional slot lacks the interpreter super implementation"
            raise ValueError(msg)
        root = vars(type)["__base__"].__get__(int, type(int))
        if ancestry[-1] is not root:
            msg = "native optional slot lacks the interpreter object root"
            raise ValueError(msg)
        absent = root()
        stored = getter(super_type(predecessor, value), name, absent)
        current = vars(type)["__mro__"].__get__(type(value), type(type(value)))
        if (
            type(value) is not native
            or len(current) != len(ancestry)
            or any(
                left is not right for left, right in zip(current, ancestry, strict=True)
            )
            or cls._class_namespace(owner).get(name) is not descriptor
        ):
            msg = "native optional slot context changed during observation"
            raise ValueError(msg)
        return (False, None) if stored is absent else (True, stored)

    @staticmethod
    def _native_type(
        value: p.AttributeProbe | None, *expected: t.Infra.NativeType
    ) -> bool:
        """Compare type identity without invoking an authored metaclass hash.

        Returns:
            Whether the exact native type matches one of the supplied identities.

        """
        native = type(value)
        return any(native is candidate for candidate in expected)

    @staticmethod
    def _native_text(value: p.AttributeProbe | None, expected: str) -> bool:
        """Reject authored equality before comparing native metadata text.

        Returns:
            Whether the value is exact native text equal to the expected text.

        """
        return type(value) is str and value == expected

    @staticmethod
    def _is_native[NativeT](
        value: t.Infra.NativeOperand,
        native: type[NativeT],
    ) -> TypeGuard[NativeT]:
        """Retain an exact native identity without reading authored attributes.

        Returns:
            Whether the value has exactly the supplied interpreter type.

        """
        return type(value) is native

    @staticmethod
    def _is_function_binding(
        value: t.Infra.NativeOperand,
    ) -> TypeGuard[p.Infra.FunctionDescriptor]:
        """Admit the two interpreter-owned function wrapper slots.

        Returns:
            Whether the value stores a classmethod or staticmethod function.

        """
        return type(value) is classmethod or type(value) is staticmethod

    @staticmethod
    def _is_descriptor(
        value: t.Infra.NativeOperand,
    ) -> TypeGuard[t.Infra.NativeDescriptor]:
        """Admit exact native descriptor storage without executing a hook.

        Returns:
            Whether the value is an interpreter descriptor with native metadata.

        """
        native = type(value)
        return (
            native is GetSetDescriptorType
            or native is MemberDescriptorType
            or native is ClassMethodDescriptorType
            or native is MethodDescriptorType
            or native is WrapperDescriptorType
        )

    @staticmethod
    def _is_operand_sequence(
        value: t.Infra.NativeOperand,
    ) -> TypeGuard[Iterable[t.Infra.NativeOperand]]:
        """Admit exact native operand sequences before iterating their values.

        Returns:
            Whether the value has callback-free native sequence storage.

        """
        native = type(value)
        return any(
            native is expected for expected in (tuple, list, set, frozenset, deque)
        )

    @staticmethod
    def _is_operand_mapping(
        value: t.Infra.NativeOperand,
    ) -> TypeGuard[dict[t.Infra.NativeOperand, t.Infra.NativeOperand]]:
        """Admit exact native dictionary storage before reading its entries.

        Returns:
            Whether the value has exactly the interpreter dictionary type.

        """
        return type(value) is dict

    @staticmethod
    def _is_operand_tuple(
        value: t.Infra.NativeOperand,
    ) -> TypeGuard[tuple[t.Infra.NativeOperand, ...]]:
        """Retain exact native tuple contents without untyped element inference.

        Returns:
            Whether the value is exactly an interpreter tuple.

        """
        return type(value) is tuple

    @staticmethod
    @overload
    def _type_attr(
        member: Literal["__name__", "__qualname__"],
        obj: t.Infra.NativeType,
        owner: t.Infra.NativeType,
    ) -> str: ...

    @staticmethod
    @overload
    def _type_attr(
        member: Literal["__bases__"],
        obj: t.Infra.NativeType,
        owner: t.Infra.NativeType,
    ) -> tuple[t.Infra.NativeType, ...]: ...

    @staticmethod
    @overload
    def _type_attr(
        member: str,
        obj: t.Infra.NativeType,
        owner: t.Infra.NativeType,
    ) -> p.AttributeProbe | None: ...

    @staticmethod
    def _type_attr(
        member: str,
        obj: t.Infra.NativeType,
        owner: t.Infra.NativeType,
    ) -> p.AttributeProbe | None:
        """Read a native type member through its defining descriptor.

        Returns:
            The exact stored native member value.

        """
        descriptor: p.Infra.NativeStorageSlot[p.AttributeProbe | None] = vars(type)[
            member
        ]
        return descriptor.__get__(obj, owner)

    @staticmethod
    def _native_mro(
        owner: t.Infra.NativeType,
    ) -> Sequence[t.Infra.NativeType]:
        """Read native method resolution order without metaclass hooks.

        Returns:
            The interpreter-owned method resolution order.

        """
        descriptor: p.Infra.NativeStorageSlot[Sequence[t.Infra.NativeType]] = vars(
            type
        )["__mro__"]
        return descriptor.__get__(owner, type(owner))

    @staticmethod
    def _module_namespace(
        value: t.Infra.NativeOperand,
    ) -> dict[str, t.Infra.NativeOperand]:
        """Read native module storage without authored attribute lookup.

        Returns:
            The interpreter-owned module dictionary.

        """
        descriptor: p.Infra.NativeStorageSlot[dict[str, t.Infra.NativeOperand]] = vars(
            ModuleType
        )["__dict__"]
        return descriptor.__get__(value, type(value))

    @classmethod
    def producer_selection(
        cls,
        entrypoint: t.Infra.NativeOperand,
    ) -> p.Result[p.Infra.SourceClassReference]:
        """Elect a source-owned callable or receiver through static lexical storage.

        Returns:
            The lexical source reference or its admission failure.

        """
        if cls._is_native(entrypoint, MethodType):
            return cls._producer_bound_reference(entrypoint)
        value = entrypoint
        if cls._is_class(value):
            module = cls._class_namespace(value).get("__module__")
            qualified = cls._type_attr("__qualname__", value, type(value))
        elif cls._is_native(value, FunctionType):
            module = value.__globals__.get("__name__")
            qualified = value.__code__.co_qualname
        else:
            return r[p.Infra.SourceClassReference].fail(
                "producer selection is not a native function or source class"
            )
        if not cls._is_native(module, str):
            return r[p.Infra.SourceClassReference].fail(
                "producer entrypoint has no source module"
            )
        source = FlextInfraWorkspaceEnvironmentProvenance.module_source(module)
        if source.failure:
            return r[p.Infra.SourceClassReference].from_failure(source)
        state = u.Cli.atomic_read_binary_file_state(source.value, required=True)
        if state.failure:
            return r[p.Infra.SourceClassReference].from_failure(state)
        return cls._producer_lexical_reference(module, qualified, value)

    @classmethod
    def _producer_lexical_reference(
        cls,
        module: str,
        qualified: str,
        value: t.Infra.NativeOperand,
    ) -> p.Result[p.Infra.SourceClassReference]:
        """Resolve a physically admitted producer through native lexical storage.

        Returns:
            The exact lexical reference or its binding admission failure.

        """
        attributes = tuple(qualified.split("."))
        if any(not component.isidentifier() for component in attributes):
            return r[p.Infra.SourceClassReference].fail(
                "producer selection has no portable source declaration"
            )
        current: t.Infra.NativeOperand = sys.modules[module]
        for component in attributes:
            namespace = next(
                (
                    item
                    for item in cls._receiver_namespaces(current)
                    if component in item
                ),
                None,
            )
            if namespace is None:
                return r[p.Infra.SourceClassReference].fail(
                    "producer selection has no source-owned lexical binding: "
                    f"{qualified}",
                )
            current = cls._lexical_stored_value(current, namespace[component])
        if current is not value and not (
            cls._is_native(current, MethodType)
            and cls._is_native(value, MethodType)
            and current.__func__ is value.__func__
            and current.__self__ is value.__self__
        ):
            return r[p.Infra.SourceClassReference].fail(
                f"producer callable differs from its source binding: {qualified}",
            )
        return r.ok(
            m.Infra.SourceClassReference(target=module, attributes=attributes),
        )

    @classmethod
    def producer_selections(
        cls,
        entrypoint: t.Infra.NativeOperand,
        collaborators: Sequence[t.Infra.NativeOperand],
    ) -> p.Result[tuple[p.Infra.SourceClassReference, ...]]:
        """Retain actual entrypoints, receiver types and explicitly wired ports.

        Returns:
            Unique lexical source references or the first admission failure.

        """
        result_type = r[tuple[p.Infra.SourceClassReference, ...]]
        selected: dict[tuple[str, t.StrTuple], p.Infra.SourceClassReference] = {}
        for callable_root in (entrypoint, *collaborators):
            nominated = cls.producer_selection(callable_root)
            if nominated.failure:
                return result_type.from_failure(nominated)
            identity = (nominated.value.target, nominated.value.attributes)
            selected[identity] = nominated.value
        return result_type.ok(tuple(selected.values()))

    @classmethod
    def _lexical_stored_value(
        cls,
        receiver: t.Infra.NativeOperand,
        stored: t.Infra.NativeOperand,
    ) -> t.Infra.NativeOperand:
        """Bind interpreter method descriptors without authored attribute lookup.

        Returns:
            The native binding, retaining its actual receiver.

        """
        owner = receiver if cls._is_class(receiver) else type(receiver)
        class_binding = type(stored) is classmethod
        if cls._is_function_binding(stored):
            return (
                MethodType(stored.__func__, owner) if class_binding else stored.__func__
            )
        if cls._is_descriptor(stored) and (
            (
                type(stored) is MemberDescriptorType
                and stored.__objclass__ in cls._native_mro(type(receiver))
            )
            or (
                type(stored) is GetSetDescriptorType
                and stored.__objclass__
                in {
                    type,
                    object,
                    FunctionType,
                    MethodType,
                    ModuleType,
                    property,
                }
            )
        ):
            read_slot: Callable[[t.Infra.NativeOperand], t.Infra.NativeOperand] = (
                stored.__get__
            )
            return read_slot(receiver)
        if type(stored) is FunctionType and not (
            cls._is_class(receiver) or isinstance(receiver, ModuleType)
        ):
            return MethodType(stored, receiver)
        return stored

    @classmethod
    def _producer_bound_reference(
        cls,
        entrypoint: MethodType,
    ) -> p.Result[p.Infra.SourceClassReference]:
        """Elect a bound invocation instead of separately nominating construction.

        Returns:
            The receiver's lexical call, or an unowned receiver admission failure.

        """
        receiver = entrypoint.__self__
        owner = receiver if cls._is_class(receiver) else type(receiver)
        module_name = cls._type_attr("__module__", owner, type(owner))
        if not cls._is_native(module_name, str):
            return r[p.Infra.SourceClassReference].fail(
                "bound producer has no native receiver module"
            )
        module = sys.modules.get(module_name)
        if module is None:
            return r[p.Infra.SourceClassReference].fail(
                "bound producer has no native receiver module"
            )
        roots = (
            (cls._type_attr("__qualname__", owner, type(owner)),)
            if cls._is_class(receiver)
            else tuple(
                name
                for name, value in cls._module_namespace(module).items()
                if value is receiver
            )
        )
        for namespace in cls._receiver_namespaces(receiver):
            for name, stored in namespace.items():
                function = (
                    stored.__func__
                    if cls._is_function_binding(stored)
                    or cls._is_native(stored, MethodType)
                    else stored
                )
                if function is not entrypoint.__func__:
                    continue
                bound = cls._lexical_stored_value(receiver, stored)
                if not (
                    cls._is_native(bound, MethodType)
                    and bound.__func__ is entrypoint.__func__
                    and bound.__self__ is receiver
                ):
                    continue
                for root in roots:
                    selected = cls._producer_lexical_reference(
                        module_name, f"{root}.{name}", entrypoint
                    )
                    if selected.success:
                        return selected
        return r[p.Infra.SourceClassReference].fail(
            "bound producer receiver has no declared lexical binding"
        )

    @staticmethod
    def _class_namespace(
        value: t.Infra.NativeOperand,
    ) -> Mapping[str, t.Infra.NativeOperand]:
        """Read exact class storage through the interpreter type descriptor.

        Returns:
            The native class namespace, without authored metaclass lookup.

        """
        descriptor: p.Infra.NativeStorageSlot[Mapping[str, t.Infra.NativeOperand]] = (
            vars(type)["__dict__"]
        )
        return descriptor.__get__(value, type(value))

    @classmethod
    def _native_container_operands(
        cls,
        name: str,
        item: p.AttributeProbe,
    ) -> Sequence[tuple[str, p.AttributeProbe | None]] | None:
        """Read ordered native container edges before executable classification.

        Returns:
            The exact container edges, or no matching native container.

        """
        children: list[t.Infra.NativeOperand] | None = None
        native = type(item)
        if cls._is_operand_sequence(item) and native is not deque:
            children = list(item)
            if native is frozenset or native is set:
                children.sort(key=lambda child: cls._value(child, construction=True))
        if children is not None:
            return tuple(
                (f"{name}.{index}", child) for index, child in enumerate(children)
            )
        if cls._is_operand_mapping(item):
            entries: Sequence[tuple[p.AttributeProbe, p.AttributeProbe]] = tuple(
                item.items()
            )
            return tuple(
                (f"{name}.{index}.{part}", child)
                for index, pair in enumerate(entries)
                for part, child in enumerate(pair)
            )
        if native is MappingProxyType:
            return ((f"{name}.mapping", cls._native_mapping_proxy_backing(item)),)
        if (slice_state := cls._slice_state(item)) is not None:
            return tuple(
                (f"{name}.{attribute}", stored)
                for attribute, stored in zip(
                    ("start", "stop", "step"), slice_state, strict=True
                )
            )
        if (alias_state := cls._generic_alias_state(item)) is not None:
            operands = [
                (f"{name}.{attribute}", stored) for attribute, stored in alias_state
            ]
            if type(item) is not GenericAlias:
                operands.append((f"{name}.type", type(item)))
            return tuple(operands)
        return None

    @classmethod
    def _executable_operands(
        cls,
        binding: str,
        value: p.AttributeProbe | None,
        *,
        role: Literal["execution", "storage_type"] = "execution",
    ) -> Sequence[tuple[str, p.AttributeProbe, Literal["execution", "storage_type"]]]:
        """Retain nested executable operands through exact native containers.

        Returns:
            Ordered executable references reached through admitted native storage.

        """
        # The 21fcf255 walker links reduced arguments to the existing code proof.
        pending: list[tuple[str, p.AttributeProbe | None]] = [(binding, value)]
        seen: dict[int, p.AttributeProbe] = {}
        result: list[
            tuple[str, p.AttributeProbe, Literal["execution", "storage_type"]]
        ] = []
        while pending:
            name, item = pending.pop()
            if item is None or id(item) in seen:
                continue
            seen[id(item)] = item
            children = cls._native_container_operands(name, item)
            if children is not None:
                pending.extend(children)
            elif cls._is_class(item):
                result.append((name, item, role))
            elif cls._callable_storage(item):
                result.append((name, item, "execution"))
            elif cls._python_storage_class(type(item)):
                storage = cls._instance_storage(item)
                # Empty Python slots still retain a physical receiver type.
                result.append((f"{name}.receiver_type", type(item), "execution"))
                pending.extend(
                    (f"{name}.{attribute}", stored)
                    for attribute, present, stored in storage
                    if present
                )
        return tuple(result)

    @staticmethod
    def _native_metadata_slot(
        slots: Mapping[str, t.Infra.NativeOperand],
        attribute: str,
    ) -> t.Infra.NativeDescriptor | None:
        """Read one exact native metadata descriptor from a class namespace.

        Returns:
            The native metadata slot, or None when the slot is not admitted.

        """
        slot = slots.get(attribute)
        if FlextInfraWorkspaceNativeReference._is_descriptor(slot) and (
            FlextInfraWorkspaceNativeReference._is_native(slot, GetSetDescriptorType)
            or FlextInfraWorkspaceNativeReference._is_native(slot, MemberDescriptorType)
        ):
            return slot
        return None

    @classmethod
    def _extension_metadata(
        cls,
        value: t.Infra.NativeOperand,
        slots: Mapping[str, t.Infra.NativeOperand],
    ) -> p.Result[Mapping[str, str]]:
        """Read exact native extension metadata slots without authored accessors.

        Returns:
            The native supplier, name and qualified name, or its first failure.

        """
        native = type(value)
        metadata: dict[str, str] = {}
        for attribute in ("__module__", "__name__", "__qualname__"):
            descriptor = cls._native_metadata_slot(slots, attribute)
            if descriptor is None:
                return r[Mapping[str, str]].fail(
                    f"extension callback lacks a native metadata slot: {attribute} "
                    f"type={native.__module__}.{native.__qualname__}",
                )
            if descriptor.__objclass__ is not native:
                return r[Mapping[str, str]].fail(
                    "extension callback metadata belongs to another native type",
                )
            observed = descriptor.__get__(value, descriptor.__objclass__)
            if type(observed) is not str:
                return r[Mapping[str, str]].fail(
                    f"extension callback metadata is not text: {attribute}",
                )
            metadata[attribute] = observed
        return r.ok(metadata)

    @classmethod
    def _extension_callback(
        cls,
        value: t.Infra.NativeOperand,
        binding: str,
    ) -> p.Result[tuple[str, str, str]]:
        """Read registered native extension slots without authored accessors.

        Returns:
            Supplier, name and qualified name, or the first admission failure.

        """
        native = type(value)
        slots = cls._class_namespace(native)
        captured = cls._extension_metadata(value, slots)
        if captured.failure:
            return r[tuple[str, str, str]].from_failure(captured)
        metadata = captured.value
        supplier = sys.modules.get(metadata["__module__"])
        if type(supplier) is not ModuleType or supplier.__spec__ is None:
            return r[tuple[str, str, str]].fail(
                "extension callback lacks its registered native supplier",
            )
        if not isinstance(supplier.__spec__.loader, ExtensionFileLoader):
            return r[tuple[str, str, str]].fail(
                "extension callback supplier is not a native extension: "
                f"{metadata['__module__']}.{metadata['__qualname__']} "
                f"type={native.__module__}.{native.__qualname__} "
                f"loader={type(supplier.__spec__.loader).__qualname__}",
            )
        if slots.get("__globals__") is not None:
            return cls._extension_globals_reference(value, metadata, slots, supplier)
        return cls._extension_lexical_reference(
            value,
            native,
            cls._module_namespace(supplier),
            metadata,
            binding,
        )

    @classmethod
    def _extension_globals_reference(
        cls,
        value: t.Infra.NativeOperand,
        metadata: Mapping[str, str],
        slots: Mapping[str, t.Infra.NativeOperand],
        supplier: ModuleType,
    ) -> p.Result[tuple[str, str, str]]:
        """Authenticate an extension's native globals against its actual supplier.

        Returns:
            The registered callback identity or its native globals failure.

        """
        globals_slot = cls._native_metadata_slot(slots, "__globals__")
        if globals_slot is None or globals_slot.__objclass__ is not type(value):
            return r[tuple[str, str, str]].fail(
                "extension callback globals are not native storage",
            )
        if globals_slot.__get__(value, globals_slot.__objclass__) is not vars(supplier):
            return r[tuple[str, str, str]].fail(
                "extension callback globals differ from its native supplier: "
                f"{metadata['__module__']}.{metadata['__qualname__']}",
            )
        return r.ok((
            metadata["__module__"],
            metadata["__name__"],
            metadata["__qualname__"],
        ))

    @classmethod
    def _extension_lexical_reference(
        cls,
        value: t.Infra.NativeOperand,
        native: t.Infra.NativeType,
        namespace: Mapping[str, t.Infra.NativeOperand],
        metadata: Mapping[str, str],
        binding: str,
    ) -> p.Result[tuple[str, str, str]]:
        """Authenticate an extension callback in its elected native namespace.

        Returns:
            The registered callback identity or its lexical admission failure.

        """
        components = metadata["__qualname__"].split(".")
        lexical_owner = None
        for component in components[:-1]:
            owner = namespace.get(component)
            if not cls._is_class(owner):
                return r[tuple[str, str, str]].fail(
                    "extension callback has no registered lexical owner",
                )
            lexical_owner = owner
            namespace = cls._class_namespace(owner)
        registered = namespace.get(components[-1])
        descriptor_owner: type | None = None
        if registered is not value and cls._is_descriptor(registered):
            descriptor_owner = registered.__objclass__
        registered_functions = (
            registered.__func__ if cls._is_function_binding(registered) else registered
            for registered in namespace.values()
        )
        if not any(registered is value for registered in registered_functions):
            return r[tuple[str, str, str]].fail(
                "extension callback differs from its registered descriptor: "
                f"{metadata['__module__']}.{metadata['__qualname__']}",
                error_data={
                    "binding": binding,
                    "supplier": metadata["__module__"],
                    "name": metadata["__name__"],
                    "qualname": metadata["__qualname__"],
                    "native_type": cls._symbol(native),
                    "registered_descriptor_present": components[-1] in namespace,
                    "registered_descriptor_kind": (
                        cls._symbol(type(registered))
                        if components[-1] in namespace
                        else None
                    ),
                    "registered_lexical_owner": (
                        cls._symbol(lexical_owner)
                        if lexical_owner is not None
                        else None
                    ),
                    "registered_descriptor_owner": (
                        cls._symbol(descriptor_owner)
                        if descriptor_owner is not None
                        and cls._is_class(descriptor_owner)
                        else None
                    ),
                },
            )
        return r.ok((
            metadata["__module__"],
            metadata["__name__"],
            metadata["__qualname__"],
        ))

    @classmethod
    def _native_wrapper_kind(cls, value: p.AttributeProbe) -> str | None:
        """Identify exact interpreter wrapper types through their registered exports.

        Returns:
            The registered native wrapper kind, or no matching wrapper.

        """
        supplier = sys.modules.get("_functools")
        if type(supplier) is not ModuleType:
            return None
        namespace = vars(supplier)
        native = type(value)
        if native is namespace.get("_lru_cache_wrapper"):
            return "lru_cache"
        if native is namespace.get("partial"):
            return "partial"
        return None

    @classmethod
    def _native_wrapper_function(
        cls,
        value: t.Infra.NativeOperand,
        kind: str,
    ) -> p.Result[p.AttributeProbe]:
        """Read native callable slots, never the mutable __wrapped__ facade.

        Returns:
            The interpreter-owned callable or its admission failure.

        """
        native = type(value)
        namespace = cls._class_namespace(native)
        if kind == "partial":
            slot = namespace.get("func")
            if (
                not cls._is_native(slot, MemberDescriptorType)
                or slot.__objclass__ is not native
            ):
                return r[p.AttributeProbe].fail(
                    "native partial lacks its interpreter-owned function slot",
                )
            return r.ok(slot.__get__(value, slot.__objclass__))
        authority = cls._native_cache_authority()
        if authority.failure:
            return r[p.AttributeProbe].from_failure(authority)
        storage = namespace.get("__dict__")
        if (
            not cls._is_native(storage, GetSetDescriptorType)
            or storage.__objclass__ is not native
        ):
            return r[p.AttributeProbe].fail(
                "native cache wrapper lacks interpreter-owned dictionary storage",
            )
        attributes: dict[str, t.Infra.NativeOperand] = storage.__get__(
            value, storage.__objclass__
        )
        return cls._native_cache_topology(value, native, attributes)

    @classmethod
    def _native_wrapper_parts(
        cls, value: t.Infra.NativeOperand, kind: str, binding: str
    ) -> p.Result[
        tuple[
            p.AttributeProbe,
            Mapping[str, t.Infra.NativeOperand],
            tuple[tuple[str, t.Infra.NativeOperand], ...],
        ]
    ]:
        """Read executable wrapper storage separately from operational cache data.

        Returns:
            Original function, attribute storage and partial arguments, or refusal.

        """
        result_type = r[
            tuple[
                p.AttributeProbe,
                Mapping[str, t.Infra.NativeOperand],
                tuple[tuple[str, t.Infra.NativeOperand], ...],
            ]
        ]
        function = cls._native_wrapper_function(value, kind)
        if function.failure:
            return result_type.from_failure(function)
        native = type(value)
        namespace = cls._class_namespace(native)
        storage = namespace.get("__dict__")
        if not cls._is_native(storage, GetSetDescriptorType) or (
            storage.__objclass__ is not native
        ):
            return result_type.fail(
                f"native wrapper has no interpreter-owned attributes: {binding}"
            )
        attributes: Mapping[str, t.Infra.NativeOperand] = storage.__get__(
            value, storage.__objclass__
        )
        arguments: list[tuple[str, t.Infra.NativeOperand]] = []
        if kind == "partial":
            for name in ("args", "keywords"):
                slot = namespace.get(name)
                if not cls._is_native(slot, MemberDescriptorType) or (
                    slot.__objclass__ is not native
                ):
                    return result_type.fail(
                        f"native partial lacks its {name} slot: {binding}"
                    )
                arguments.append((name, slot.__get__(value, slot.__objclass__)))
        return result_type.ok((function.value, attributes, tuple(arguments)))

    @classmethod
    def _native_cache_authority(cls) -> p.Result[bool]:
        """Authenticate the interpreter suppliers of native cache traversal.

        Returns:
            The confirmed traversal authority or its supplier admission failure.

        """
        for supplier_name in ("gc", "_functools"):
            elected = FlextInfraWorkspaceEnvironmentProvenance.module_source(
                supplier_name,
            )
            if elected.failure:
                return r[bool].from_failure(elected)
            if elected.value != Path(sys.executable).resolve():
                return r[bool].fail(
                    "native cache topology supplier is not the elected interpreter: "
                    f"{supplier_name}={elected.value}",
                )
        supplier = sys.modules.get("gc")
        registered = (
            type(supplier) is ModuleType
            and vars(supplier).get("get_referents") is get_referents
        )
        if (
            not registered
            or type(get_referents) is not BuiltinFunctionType
            or not cls._native_text(get_referents.__module__, "gc")
            or not cls._native_text(get_referents.__name__, "get_referents")
            or sys.implementation.name != "cpython"
        ):
            return r[bool].fail(
                "native wrapper topology has no admitted interpreter traversal",
            )
        return r.ok(value=True)

    @classmethod
    def _native_cache_topology(
        cls,
        value: t.Infra.NativeOperand,
        native: t.Infra.NativeType,
        attributes: Mapping[str, t.Infra.NativeOperand],
    ) -> p.Result[p.AttributeProbe]:
        """Elect a native cache function from its admitted traversal layout.

        Returns:
            The exact executable slot or its topology admission failure.

        """
        references = get_referents(value)
        # CPython's authenticated lru_cache_tp_traverse visits cached data before
        # cache storage and its executable func slot immediately after storage.
        # __wrapped__ and callable cache results never elect that native slot.
        if not any(item is native for item in references) or not any(
            item is attributes for item in references
        ):
            return r[p.AttributeProbe].fail(
                "native cache wrapper has an unsupported interpreter traversal layout",
            )
        caches = [
            index
            for index, item in enumerate(references)
            if type(item) is dict and item is not attributes
        ]
        if not caches:
            return r[p.AttributeProbe].fail(
                "native cache wrapper has no unique interpreter-owned cache storage",
            )
        cache_index = caches[-1]
        if cache_index + 1 >= len(references):
            return r[p.AttributeProbe].fail(
                "native cache wrapper executable topology is ambiguous",
            )
        function = references[cache_index + 1]
        if not cls._callable_storage(function):
            return r[p.AttributeProbe].fail(
                "native cache wrapper has no executable function slot"
            )
        if attributes.get("__wrapped__") is not function:
            return r[p.AttributeProbe].fail(
                "native cache wrapper facade differs from its executable function slot",
            )
        return r.ok(function)

    @classmethod
    def _callable_storage(cls, value: t.Infra.NativeOperand) -> bool:
        """Find callback storage without asking the object for its attributes.

        Returns:
            Whether the native method resolution order contains a call slot.

        """
        return any(
            "__call__" in cls._class_namespace(owner)
            for owner in vars(type)["__mro__"].__get__(
                type(value),
                type(type(value)),
            )
        )

    @staticmethod
    def _native_instance_referents(
        value: t.Infra.NativeOperand,
    ) -> tuple[t.Infra.NativeOperand, ...]:
        """Read native argument storage through authenticated CPython traversal.

        Returns:
            Native referents other than the instance's own type.

        Raises:
            ValueError: The interpreter traversal has no admitted supplier.

        """
        supplier = sys.modules.get("gc")
        if (
            type(supplier) is not ModuleType
            or vars(supplier).get("get_referents") is not get_referents
            or type(get_referents) is not BuiltinFunctionType
            or get_referents.__module__ != "gc"
            or sys.implementation.name != "cpython"
        ):
            msg = "native callable storage has no admitted interpreter traversal"
            raise ValueError(msg)
        return tuple(item for item in get_referents(value) if item is not type(value))

    @classmethod
    def _native_cache_state(cls, value: t.Infra.NativeOperand) -> p.Result[str]:
        """Retain operational reference identities through authenticated native GC.

        Returns:
            Serialized native referent identities.

        """
        return r.ok(
            dumps(
                tuple(
                    (cls._symbol(type(item)), id(item))
                    for item in cls._native_instance_referents(value)
                )
            )
        )

    @classmethod
    def _native_iterator_receiver(cls, value: t.Infra.NativeOperand) -> bool:
        """Prove a bound next slot on a registered native iterator type.

        Returns:
            Whether native ownership proves both iterator slots and the type.

        """
        if not cls._native_builtin(value) or value.__name__ != "__next__":
            return False
        native = type(value.__self__)
        namespace = cls._class_namespace(native)
        for name in ("__iter__", "__next__"):
            slot = namespace.get(name)
            if (
                not cls._is_descriptor(slot)
                or not (
                    cls._is_native(slot, MethodDescriptorType)
                    or cls._is_native(slot, WrapperDescriptorType)
                )
                or slot.__objclass__ is not native
            ):
                return False
        supplier_name = cls._type_attr("__module__", native, type(native))
        supplier = (
            sys.modules.get(supplier_name)
            if cls._is_native(supplier_name, str)
            else None
        )
        return type(supplier) is ModuleType and any(
            registered is native for registered in vars(supplier).values()
        )

    @classmethod
    def _is_class(
        cls,
        value: t.Infra.NativeOperand,
    ) -> TypeGuard[type]:
        """Recognize a class through native metaclass storage, never __class__.

        Returns:
            Whether its native metaclass ancestry contains type.

        """
        return any(base is type for base in cls._native_mro(type(value)))

    @classmethod
    def _native_builtin(
        cls,
        value: t.Infra.NativeOperand,
    ) -> TypeGuard[t.Infra.NativeBuiltinCallable]:
        """Recognize interpreter callable ancestry, including native subtypes.

        Returns:
            Whether native ancestry contains an admitted builtin callable type.

        """
        return any(
            owner is BuiltinFunctionType or owner is MethodWrapperType
            for owner in cls._native_mro(type(value))
        )

    @classmethod
    def _bound_native_symbol(cls, value: t.Infra.NativeBuiltinCallable) -> str:
        """Find an admitted native method's exact defining receiver descriptor.

        Returns:
            The receiver owner's symbolic method identity.

        Raises:
            TypeError: No native descriptor binds the admitted receiver.

        """
        receiver = value.__self__
        class_receiver = cls._is_class(receiver)
        receiver_owner = receiver if cls._is_class(receiver) else type(receiver)
        for owner in cls._native_mro(receiver_owner):
            descriptor = cls._class_namespace(owner).get(value.__name__)
            if cls._is_function_binding(descriptor):
                descriptor = descriptor.__func__
            if descriptor is value:
                return f"{cls._symbol(owner)}.{value.__name__}"
            if (
                cls._is_descriptor(descriptor)
                and any(
                    cls._is_native(descriptor, kind)
                    for kind in (
                        ClassMethodDescriptorType,
                        MethodDescriptorType,
                        WrapperDescriptorType,
                    )
                )
                and descriptor.__objclass__ is owner
            ):
                bound = descriptor.__get__(
                    None if class_receiver else receiver,
                    receiver_owner,
                )
                if type(bound) is type(value) and bound == value:
                    return f"{cls._symbol(owner)}.{value.__name__}"
        msg = (
            "native callable has no defining descriptor for its receiver: "
            f"{cls._symbol(receiver_owner)}.{value.__name__}"
        )
        raise TypeError(msg)

    @classmethod
    def _symbol_metadata(
        cls,
        value: t.Infra.NativeOperand,
    ) -> tuple[t.Infra.NativeOperand, str]:
        """Read native symbolic metadata with its original kind precedence.

        Returns:
            The stored module and qualified name without registration election.

        """
        if cls._is_class(value):
            module = cls._type_attr("__module__", value, type(value))
            name = cls._type_attr("__qualname__", value, type(value))
        elif cls._is_native(value, MethodWrapperType):
            module = None
            name = value.__qualname__
        elif cls._is_native(value, FunctionType):
            module = value.__module__
            name = value.__qualname__
        elif cls._native_builtin(value):
            module_slot: p.Infra.NativeStorageSlot[str | None] = vars(
                BuiltinFunctionType
            )["__module__"]
            module = module_slot.__get__(value, type(value))
            name = value.__qualname__
        elif type(value) is ModuleType:
            module, name = value.__name__, ""
        else:
            module = cls._type_attr("__module__", type(value), type(type(value)))
            name = cls._type_attr("__qualname__", type(value), type(type(value)))
        return module, name

    @classmethod
    def _symbol(cls, value: t.Infra.NativeOperand) -> str:
        if (
            cls._native_builtin(value)
            and value.__self__ is not None
            and type(value.__self__) is not ModuleType
        ):
            return cls._bound_native_symbol(value)
        module, name = cls._symbol_metadata(value)
        if type(module) is str:
            return f"{module}::{name}"
        if module is None and cls._native_builtin(value) and type(name) is str:
            registered: t.Infra.NativeOperand = sys.modules.get("builtins")
            for component in name.split("."):
                namespace: Mapping[str, t.Infra.NativeOperand] = (
                    cls._class_namespace(registered)
                    if cls._is_class(registered)
                    else cls._module_namespace(registered)
                    if type(registered) is ModuleType
                    else {}
                )
                registered = namespace.get(component)
            if cls._is_native(registered, staticmethod):
                registered = registered.__func__
            if registered is value:
                return f"builtins::{name}"
        if type(module) is GetSetDescriptorType or type(module) is MemberDescriptorType:
            owner = value if cls._is_class(value) else type(value)
            builtin_module = sys.modules.get("builtins")
            owner_name = cls._type_attr("__name__", owner, type(owner))
            if (
                type(builtin_module) is ModuleType
                and vars(builtin_module).get(owner_name) is owner
            ):
                origin = FlextInfraWorkspaceEnvironmentProvenance.module_source(
                    "builtins",
                )
                if origin.failure:
                    raise TypeError(origin.error)
                return f"builtins::{name}"
            msg = (
                "native module descriptor has no registered interpreter owner: "
                f"qualified={name}; "
                f"module_type={
                    vars(type)['__qualname__'].__get__(type(module), type(type(module)))
                }"
            )
            raise TypeError(
                msg,
            )
        msg = (
            "native symbolic metadata has no text or descriptor module: "
            f"qualified={name}; "
            f"module_type={
                cls._type_attr('__name__', type(module), type(type(module)))
            }; "
            f"value_type={cls._type_attr('__name__', type(value), type(type(value)))}"
        )
        raise TypeError(
            msg,
        )

    @classmethod
    def _language_singleton(cls, value: p.AttributeProbe | None) -> str | None:
        """Recognize language singletons independently of mutable builtin aliases.

        Returns:
            The authenticated builtin singleton name, or no matching singleton.

        Raises:
            ValueError: The singleton's native owner or elected export differs.

        """
        if value is ...:
            export, identity = "Ellipsis", ...
        else:
            integer = int
            comparison = cls._class_namespace(integer)["__eq__"]
            if (
                not cls._is_native(comparison, WrapperDescriptorType)
                or comparison.__objclass__ is not integer
            ):
                msg = "language comparison has no native integer owner"
                raise ValueError(msg)
            identity = comparison.__get__(0, integer)("")
            if value is not identity:
                return None
            export = "NotImplemented"
        builtins = sys.modules.get("builtins")
        elected = FlextInfraWorkspaceEnvironmentProvenance.module_source(
            "builtins"
        ).unwrap()
        if (
            sys.implementation.name != "cpython"
            or elected != Path(sys.executable).resolve()
            or type(builtins) is not ModuleType
            or vars(builtins).get(export) is not identity
        ):
            msg = "language singleton differs from its elected builtin export"
            raise ValueError(msg)
        return export

    @classmethod
    def _typing_singleton(cls, value: p.AttributeProbe) -> str | None:
        """Prove CPython's object-header-only NoDefault intrinsic without calls.

        Returns:
            The authenticated intrinsic identity, or no matching singleton.

        Raises:
            ValueError: The native intrinsic's exports, type or storage differs.

        """
        owner = sys.modules.get("_typing")
        public = sys.modules.get("typing")
        if type(owner) is not ModuleType or vars(owner).get("NoDefault") is not value:
            return None
        elected = FlextInfraWorkspaceEnvironmentProvenance.module_source(
            "_typing"
        ).unwrap()
        native = type(value)
        if (
            sys.implementation.name != "cpython"
            or elected != Path(sys.executable).resolve()
            or type(public) is not ModuleType
            or vars(public).get("NoDefault") is not value
            or type(native) is not type
        ):
            msg = "typing singleton lacks its elected interpreter exports"
            raise ValueError(msg)
        namespace = cls._class_namespace(native)
        constructor = namespace.get("__new__")
        reduction = namespace.get("__reduce__")
        if (
            not cls._native_text(
                vars(type)["__name__"].__get__(native, type(native)), "NoDefaultType"
            )
            or not cls._native_text(
                vars(type)["__module__"].__get__(native, type(native)), "builtins"
            )
            or vars(type)["__base__"].__get__(native, type(native)) is not object
            or not cls._is_native(constructor, BuiltinFunctionType)
            or constructor.__self__ is not native
        ):
            msg = "typing singleton differs from its static native type contract"
            raise ValueError(msg)
        if (
            not cls._native_text(constructor.__name__, "__new__")
            or not cls._is_native(reduction, MethodDescriptorType)
            or reduction.__objclass__ is not native
            or not cls._native_text(reduction.__name__, "__reduce__")
        ):
            msg = "typing singleton differs from its static native type contract"
            raise ValueError(msg)
        for attribute in (
            "__basicsize__",
            "__itemsize__",
            "__dictoffset__",
            "__weakrefoffset__",
        ):
            descriptor = vars(type)[attribute]
            if descriptor.__get__(native, type(native)) != descriptor.__get__(
                object, type
            ):
                msg = "typing singleton has an unproved native payload"
                raise ValueError(msg)
        if any(
            cls._native_type(descriptor, MemberDescriptorType, GetSetDescriptorType)
            for descriptor in namespace.values()
        ):
            msg = "typing singleton has unproved native instance slots"
            raise ValueError(msg)
        return "_typing.NoDefault"

    @classmethod
    def _slice_state(
        cls, value: p.AttributeProbe | None
    ) -> (
        tuple[p.AttributeProbe | None, p.AttributeProbe | None, p.AttributeProbe | None]
        | None
    ):
        """Read the three retained references of the exact CPython slice type.

        Returns:
            The native start, stop and step references, or no matching slice.

        Raises:
            ValueError: The slice's native supplier, construction or storage differs.

        """
        builtins = sys.modules.get("builtins")
        if type(builtins) is not ModuleType:
            msg = "native slice has no registered builtin supplier"
            raise ValueError(msg)
        native = vars(builtins).get("slice")
        if type(value) is not native:
            return None
        elected = FlextInfraWorkspaceEnvironmentProvenance.module_source(
            "builtins"
        ).unwrap()
        if (
            sys.implementation.name != "cpython"
            or elected != Path(sys.executable).resolve()
            or type(native) is not type
            or not cls._native_text(
                vars(type)["__name__"].__get__(native, type), "slice"
            )
            or not cls._native_text(
                vars(type)["__module__"].__get__(native, type), "builtins"
            )
        ):
            msg = "native slice differs from its elected interpreter type"
            raise ValueError(msg)
        namespace = cls._class_namespace(native)
        constructor = namespace.get("__new__")
        if (
            "__module__" in namespace
            or not cls._is_native(constructor, BuiltinFunctionType)
            or constructor.__self__ is not native
            or not cls._native_text(constructor.__name__, "__new__")
            or tuple(
                sorted(
                    name
                    for name, descriptor in namespace.items()
                    if cls._native_type(
                        descriptor, MemberDescriptorType, GetSetDescriptorType
                    )
                )
            )
            != ("start", "step", "stop")
        ):
            msg = "native slice has unproved construction or storage"
            raise ValueError(msg)
        result: list[p.AttributeProbe | None] = []
        for name in ("start", "stop", "step"):
            descriptor = namespace[name]
            if (
                not cls._is_native(descriptor, MemberDescriptorType)
                or descriptor.__objclass__ is not native
                or not cls._native_text(descriptor.__name__, name)
            ):
                msg = "native slice member differs from its declared owner"
                raise ValueError(msg)
            result.append(descriptor.__get__(value, native))
        return result[0], result[1], result[2]

    @classmethod
    def _generic_alias_state(
        cls, value: p.AttributeProbe | None
    ) -> Sequence[tuple[str, p.AttributeProbe | None]] | None:
        """Read retained alias operands without populating its lazy parameters.

        Returns:
            The authenticated retained operands, or no matching generic alias.

        Raises:
            ValueError: The alias's native owner, construction or storage differs.

        """
        native = type(value)
        ancestry = vars(type)["__mro__"].__get__(native, type(native))
        if not any(owner is GenericAlias for owner in ancestry):
            return None
        supplier = sys.modules.get("types")
        elected = FlextInfraWorkspaceEnvironmentProvenance.module_source(
            "builtins"
        ).unwrap()
        if (
            sys.implementation.name != "cpython"
            or elected != Path(sys.executable).resolve()
            or type(supplier) is not ModuleType
            or vars(supplier).get("GenericAlias") is not GenericAlias
            or type(GenericAlias) is not type
        ):
            msg = "generic alias lacks its elected interpreter type"
            raise ValueError(msg)
        if not cls._native_text(
            vars(type)["__name__"].__get__(GenericAlias, type), "GenericAlias"
        ) or not cls._native_text(
            vars(type)["__module__"].__get__(GenericAlias, type), "types"
        ):
            msg = "generic alias lacks its elected interpreter type"
            raise ValueError(msg)
        namespace = cls._class_namespace(GenericAlias)
        constructor = namespace.get("__new__")
        if (
            not cls._is_native(constructor, BuiltinFunctionType)
            or constructor.__self__ is not GenericAlias
            or not cls._native_text(constructor.__name__, "__new__")
        ):
            msg = "generic alias has no native constructor owner"
            raise ValueError(msg)
        result: list[tuple[str, p.AttributeProbe | None]] = []
        for name in ("__origin__", "__args__", "__unpacked__"):
            descriptor = namespace.get(name)
            if (
                not cls._is_native(descriptor, MemberDescriptorType)
                or descriptor.__objclass__ is not GenericAlias
                or not cls._native_text(descriptor.__name__, name)
            ):
                msg = "generic alias has an unproved native member"
                raise ValueError(msg)
            result.append((name, descriptor.__get__(value, native)))
        if type(result[1][1]) is not tuple or type(result[2][1]) is not bool:
            msg = "generic alias has non-native argument or expansion storage"
            raise ValueError(msg)
        if native is not GenericAlias:
            owners = tuple(owner for owner in ancestry if owner is not GenericAlias)
            if not cls._python_storage_owners(owners):
                msg = "generic alias subclass has an unproved native payload"
                raise ValueError(msg)
            # Native operand slots and the subclass's Python storage both matter.
            result.append(("storage", cls._instance_storage(value)))
        return tuple(result)

    @classmethod
    def _value(
        cls,
        value: t.Infra.NativeOperand,
        seen: frozenset[int] = frozenset(),
        *,
        construction: bool = False,
        context: p.Infra.NativeObservationContext | None = None,
        binding: str = "",
    ) -> str:
        """Serialize one structural observation without recursively escaping JSON.

        Returns:
            The single JSON serialization of the structural observation.

        """
        return dumps(
            cls._value_data(
                value,
                seen,
                construction=construction,
                context=context,
                binding=binding,
            )
        )

    @classmethod
    def _scalar_value(
        cls,
        value: t.Infra.NativeOperand,
    ) -> t.JsonValue | None:
        """Observe exact native scalar values before inspecting any descriptors.

        Returns:
            The structural scalar value, or no matching native scalar.

        """
        native = type(value)
        if value is None:
            return ["NoneType", None]
        if (native is str or native is int or native is bool) and isinstance(
            value, str | int | bool
        ):
            return [native.__name__, value]
        if native is float and isinstance(value, float):
            return ["float", float.hex(value)]
        if native is bytes and isinstance(value, bytes):
            return ["bytes", b64encode(value).decode("ascii")]
        if value is Ellipsis:
            return ["ellipsis"]
        return None

    @classmethod
    def _value_data(
        cls,
        value: t.Infra.NativeOperand,
        seen: frozenset[int],
        *,
        construction: bool,
        context: p.Infra.NativeObservationContext | None = None,
        binding: str = "",
    ) -> t.JsonValue:
        """Observe native slots as JSON data without authored accessors.

        Returns:
            Structural values read through admitted native storage.

        Raises:
            TypeError: A native descriptor differs from its registered owner.

        """
        scalar = cls._scalar_value(value)
        if scalar is not None:
            return scalar
        if cls._is_descriptor(value):
            owner = value.__objclass__
            if cls._class_namespace(owner).get(value.__name__) is not value:
                msg = "native descriptor differs from its registered owner"
                raise TypeError(msg)
            return ["native-descriptor", cls._symbol(owner), value.__name__]
        if id(value) in seen:
            return ["cycle", cls._symbol(value)]
        seen |= {id(value)}
        return cls._retained_value(
            value, seen, context, binding, construction=construction
        )

    @classmethod
    def _sequence_value(
        cls,
        value: Iterable[t.Infra.NativeOperand],
        seen: frozenset[int],
        context: p.Infra.NativeObservationContext | None,
        binding: str,
        *,
        construction: bool,
    ) -> t.JsonValue:
        """Observe exact native sequence elements and retained deque capacity.

        Returns:
            The original ordered or canonically sorted native sequence payload.

        Raises:
            TypeError: The deque's native capacity descriptor is not authenticated.

        """
        native = type(value)
        observe = partial(
            cls._value_data,
            seen=seen,
            construction=construction,
            context=context,
            binding=binding,
        )
        items = list(map(observe, value))
        if native is deque:
            descriptor = cls._native_metadata_slot(
                cls._class_namespace(deque), "maxlen"
            )
            if (
                not cls._is_native(descriptor, GetSetDescriptorType)
                or descriptor.__objclass__ is not deque
            ):
                message = "native deque lacks its interpreter-owned maxlen slot"
                raise TypeError(message)
            if context is not None:
                context.references.append((f"{binding}.sequence_type", deque))
            return [
                "deque",
                observe(descriptor.__get__(value, deque)),
                items,
            ]
        return [
            native.__name__,
            sorted(items, key=dumps) if native is set or native is frozenset else items,
        ]

    @classmethod
    def _mapping_proxy_value(
        cls,
        value: t.Infra.NativeOperand,
        seen: frozenset[int],
        context: p.Infra.NativeObservationContext | None,
        binding: str,
        *,
        construction: bool,
    ) -> t.JsonValue:
        """Observe the actual native proxy backing under construction policy.

        Returns:
            Mutable identity or its fully observed native dictionary backing.

        Raises:
            TypeError: The proxy does not retain one exact native dictionary.

        """
        if not construction:
            return ["mutable", "mappingproxy"]
        backing = cls._native_instance_referents(value)
        if len(backing) != 1 or type(backing[0]) is not dict:
            msg = "native mappingproxy does not contain an exact interpreter dict"
            raise TypeError(msg)
        return [
            "mappingproxy",
            cls._value_data(
                backing[0],
                seen,
                construction=construction,
                context=context,
                binding=binding,
            ),
        ]

    @classmethod
    def _code_value(
        cls,
        value: t.Infra.NativeCode,
        context: p.Infra.NativeObservationContext | None,
    ) -> t.JsonValue:
        """Observe code through the same complete native compiler witness.

        Returns:
            Validated structured compiler evidence without a second slot catalog.

        """
        if context is not None and context.paths:
            value = cls._relocate_code(value, context.paths)
        return ["code", cls._code_evidence(value).model_dump(mode="json")]

    @classmethod
    def _container_value(
        cls,
        value: t.Infra.NativeOperand,
        seen: frozenset[int],
        context: p.Infra.NativeObservationContext | None,
        binding: str,
        *,
        construction: bool,
    ) -> t.JsonValue | None:
        """Observe an admitted native container without changing construction policy.

        Returns:
            Its structural payload, or no matching native container.

        """
        native = type(value)
        if (
            any(native is kind for kind in (list, set, dict, deque))
            and not construction
        ):
            return ["mutable", native.__name__]
        if cls._is_operand_sequence(value):
            return cls._sequence_value(
                value, seen, context, binding, construction=construction
            )
        if cls._is_operand_mapping(value):
            observe = partial(
                cls._value_data,
                seen=seen,
                construction=construction,
                context=context,
                binding=binding,
            )
            return [
                "dict",
                sorted([list(map(observe, pair)) for pair in value.items()], key=dumps),
            ]
        if native is MappingProxyType:
            return cls._mapping_proxy_value(
                value, seen, context, binding, construction=construction
            )
        if cls._is_native(value, CodeType):
            return cls._code_value(value, context)
        return None

    @classmethod
    def _executable_value(
        cls,
        value: t.Infra.NativeOperand,
        seen: frozenset[int],
        context: p.Infra.NativeObservationContext | None,
        binding: str,
        *,
        construction: bool,
    ) -> t.JsonValue | None:
        """Observe native executable references after the container categories.

        Returns:
            The executable payload, or no matching native executable.

        """
        native = type(value)
        observe = partial(
            cls._value_data,
            seen=seen,
            construction=construction,
            context=context,
            binding=binding,
        )
        wrapper_kind = cls._native_wrapper_kind(value)
        if wrapper_kind is not None:
            function, attributes, arguments = cls._native_wrapper_parts(
                value, wrapper_kind, binding
            ).unwrap()
            return [
                "native_wrapper",
                wrapper_kind,
                observe(function, construction=True),
                observe(attributes, construction=True),
                [
                    [name, observe(stored, construction=True)]
                    for name, stored in arguments
                ],
            ]
        if cls._is_native(value, FunctionType):
            return [
                "function",
                cls._symbol(value),
                cls._code_value(value.__code__, context),
                observe(value.__defaults__),
                observe(value.__kwdefaults__),
                observe(
                    tuple(cell.cell_contents for cell in value.__closure__ or ()),
                ),
            ]
        if native is UnionType:
            arguments = vars(UnionType)["__args__"].__get__(value, UnionType)
            return ["union", observe(arguments, construction=False)]
        if any(owner is GenericAlias for owner in cls._native_mro(native)):
            storage = vars(GenericAlias)
            return [
                "generic_alias",
                cls._symbol(native),
                *(
                    observe(storage[name].__get__(value, native), construction=False)
                    for name in ("__origin__", "__args__")
                ),
            ]
        if (
            cls._native_builtin(value)
            and value.__self__ is not None
            and not cls._is_class(value.__self__)
            and type(value.__self__) is not ModuleType
        ):
            result: t.JsonValue = [
                "native_method",
                cls._symbol(value),
                observe(
                    value.__self__,
                    binding=f"{binding}; receiver_of={cls._symbol(value)}",
                ),
            ]
        elif cls._is_class(value) or cls._native_builtin(value) or native is ModuleType:
            result = ["symbol", cls._symbol(value)]
        else:
            result = None
        return result

    @classmethod
    def _retained_value(
        cls,
        value: t.Infra.NativeOperand,
        seen: frozenset[int],
        context: p.Infra.NativeObservationContext | None,
        binding: str,
        *,
        construction: bool,
    ) -> t.JsonValue:
        """Observe a cycle-guarded value through its original storage categories.

        Returns:
            The first matching native representation in its original category order.

        """
        container = cls._container_value(
            value, seen, context, binding, construction=construction
        )
        if container is not None:
            return container
        executable = cls._executable_value(
            value, seen, context, binding, construction=construction
        )
        if executable is not None:
            return executable
        if not construction:
            return ["instance", cls._symbol(type(value))]
        return cls._instance_value(value, seen, context, binding)

    @classmethod
    def _slot_storage(
        cls,
        value: t.Infra.NativeOperand,
        name: str,
        descriptor: t.Infra.NativeDescriptor,
        elected: Mapping[str, t.Infra.NativeOperand],
        *,
        native_lookup: bool,
    ) -> tuple[Literal["shadowed", "uninitialized", "value"], t.Infra.NativeOperand]:
        """Read one native slot while retaining shadowing and absence distinctly.

        Returns:
            The original native slot category and its retained value or type.

        """
        member = type(descriptor) is MemberDescriptorType
        if member and elected[name] is not descriptor:
            return "shadowed", type(elected[name])
        absent = object()
        stored = (
            getattr(value, name, absent)
            if member and native_lookup
            else descriptor.__get__(value, descriptor.__objclass__)
        )
        return ("uninitialized", None) if stored is absent else ("value", stored)

    @classmethod
    def _storage_values(
        cls,
        value: t.Infra.NativeOperand,
        seen: frozenset[int],
        context: p.Infra.NativeObservationContext | None,
        binding: str,
    ) -> list[t.JsonValue]:
        """Observe interpreter-owned dictionaries and slots in native MRO order.

        Returns:
            The original ordered slot identities and structural payloads.

        """
        ancestry = cls._native_mro(type(value))
        elected = {
            name: descriptor
            for owner in reversed(ancestry)
            for name, descriptor in cls._class_namespace(owner).items()
        }
        native_lookup = (
            elected["__getattribute__"] is vars(object)["__getattribute__"]
            and "__getattr__" not in elected
        )
        observe = partial(
            cls._value_data,
            seen=seen,
            construction=True,
            context=context,
            binding=binding,
        )
        observed: list[t.JsonValue] = []
        for owner in ancestry:
            for name, descriptor in sorted(cls._class_namespace(owner).items()):
                if (
                    cls._is_native(descriptor, MemberDescriptorType)
                    or (
                        name == "__dict__"
                        and cls._is_native(descriptor, GetSetDescriptorType)
                    )
                ) and descriptor.__objclass__ is owner:
                    kind, stored = cls._slot_storage(
                        value, name, descriptor, elected, native_lookup=native_lookup
                    )
                    observed.append([
                        f"{cls._symbol(owner)}::{name}",
                        ["shadowed", cls._symbol(stored)]
                        if kind == "shadowed"
                        else ["uninitialized"]
                        if kind == "uninitialized"
                        else observe(stored),
                    ])
        return observed

    @classmethod
    def _instance_value(
        cls,
        value: t.Infra.NativeOperand,
        seen: frozenset[int],
        context: p.Infra.NativeObservationContext | None,
        binding: str,
    ) -> t.JsonValue:
        """Authenticate full instance storage or its registered native singleton.

        Returns:
            The original structural instance observation.

        Raises:
            ValueError: No callback-free storage or registered binding exists.

        """
        native = type(value)
        observed = cls._storage_values(value, seen, context, binding)
        observe = partial(
            cls._value_data,
            seen=seen,
            construction=True,
            context=context,
            binding=binding,
        )
        if cls._native_callable_instance(value):
            return [
                "native_callable_storage",
                cls._symbol(native),
                observed,
                [
                    observe(item, construction=True)
                    for item in cls._native_instance_referents(value)
                ],
            ]
        if observed:
            return ["storage", cls._symbol(native), observed]
        supplier = cls._native_type_supplier(native)
        if supplier is not None:
            supplier_name, module = supplier
            namespace = cls._module_namespace(module)
            bindings = tuple(
                name
                for name, registered in sorted(namespace.items())
                if registered is value
            )
            if bindings:
                FlextInfraWorkspaceEnvironmentProvenance.module_source(
                    supplier_name
                ).unwrap()
                if context is not None:
                    context.references.append((
                        f"{supplier_name}::{bindings[0]}",
                        native,
                    ))
                return ["registered_instance", cls._symbol(native), list(bindings)]
        raise ValueError(
            "native import operand has no callback-free storage or registered binding: "
            + cls._symbol(native)
            + (f"; binding={binding}" if binding else ""),
        )

    @classmethod
    def _portable_code_constant(cls, value: t.Infra.NativeOperand) -> bool:
        """Admit exact native scalar constants before the compiler encoder.

        Returns:
            Whether scalar equality is portable between native processes.

        Raises:
            TypeError: A constant has no admitted native encoding.

        """
        native = type(value)
        if (
            value is None
            or value is Ellipsis
            or value is StopIteration
            or any(native is kind for kind in (str, int, bool, bytes))
        ):
            return True
        if cls._is_native(value, float):
            return not isnan(value)
        if cls._is_native(value, complex):
            return not isnan(value.real) and not isnan(value.imag)
        if any(native is kind for kind in (list, set, dict, bytearray, memoryview)):
            return False
        message = (
            "native code constant has no admitted interpreter encoding: "
            + cls._symbol(native)
        )
        raise TypeError(message)

    @classmethod
    def _native_code_constants(
        cls, code: t.Infra.NativeCode
    ) -> tuple[t.Infra.NativeOperand, ...]:
        """Read exact native code storage without authored iteration or buffers.

        Returns:
            The interpreter-owned constant tuple.

        Raises:
            TypeError: Compiler metadata has non-native storage.

        """
        if any(
            type(value) is not str
            for value in (code.co_filename, code.co_name, code.co_qualname)
        ):
            message = "native code metadata requires exact interpreter strings"
            raise TypeError(message)
        if any(
            type(value) is not bytes
            for value in (code.co_linetable, code.co_exceptiontable)
        ):
            message = "native code metadata requires exact interpreter bytes"
            raise TypeError(message)
        names = code.co_names
        if not cls._is_operand_tuple(names) or any(
            type(name) is not str for name in names
        ):
            message = "native code names require exact interpreter string storage"
            raise TypeError(message)
        constants = code.co_consts
        if not cls._is_operand_tuple(constants):
            message = "native code constants require exact interpreter tuple storage"
            raise TypeError(message)
        return constants

    @classmethod
    def _code_nonportable_constants(
        cls, code: t.Infra.NativeCode
    ) -> tuple[tuple[tuple[int, ...], str], ...]:
        """Elect native constants before any relocation or binary encoding.

        Returns:
            Structural paths and native types whose equality is not portable.

        """
        pending: list[tuple[tuple[int, ...], t.Infra.NativeOperand]] = [
            ((), code),
        ]
        seen: set[int] = set()
        rejected: list[tuple[tuple[int, ...], str]] = []
        while pending:
            position, value = pending.pop()
            children: Iterable[t.Infra.NativeOperand]
            if cls._is_native(value, CodeType):
                children = cls._native_code_constants(value)
            elif (
                type(value) is tuple or type(value) is frozenset
            ) and cls._is_operand_sequence(value):
                children = value
            else:
                if not cls._portable_code_constant(value):
                    rejected.append((position, cls._symbol(type(value))))
                continue
            if id(value) in seen:
                continue
            seen.add(id(value))
            pending.extend(
                ((*position, index), child) for index, child in enumerate(children)
            )
        return tuple(rejected)

    @classmethod
    def _code_evidence(cls, code: t.Infra.NativeCode) -> p.Infra.NativeCodeEvidence:
        """Capture complete compiler bytes without changing code or source positions.

        Returns:
            Native compiler evidence or explicit nonportable constant markers.

        """
        nonportable = cls._code_nonportable_constants(code)
        return m.Infra.NativeCodeEvidence(
            filename=code.co_filename,
            name=code.co_name,
            firstlineno=code.co_firstlineno,
            witness=(
                None
                if nonportable
                else marshal.dumps(code, c.Infra.NATIVE_CODE_WITNESS_MARSHAL_VERSION)
            ),
            locations=None if nonportable else cls._code_locations(code),
            nonportable_constants=nonportable,
        )

    @staticmethod
    def _code_matches(
        observed: p.Infra.NativeCodeEvidence,
        reference: p.Infra.NativeCodeEvidence,
    ) -> bool:
        """Require complete compiler identity, including stack and locals kinds.

        Returns:
            Whether both observations carry the same complete portable witness.

        """
        return (
            observed.witness is not None
            and observed.model_dump() == reference.model_dump()
        )

    @staticmethod
    def _relocate_code(
        code: t.Infra.NativeCode,
        paths: Sequence[tuple[Path, Path]],
    ) -> t.Infra.NativeCode:
        """Translate authenticated staging paths using native CodeType.replace.

        Returns:
            Code retaining its identity data with staging paths relocated.

        """
        FlextInfraWorkspaceNativeReference._code_nonportable_constants(code)
        if not paths:
            return code
        filename = code.co_filename
        if not filename.startswith("<"):
            source = Path(filename)
            for staged, original in paths:
                if source.is_relative_to(staged):
                    filename = str(original / source.relative_to(staged))
                    break
        constants = tuple(
            FlextInfraWorkspaceNativeReference._relocate_code(value, paths)
            if FlextInfraWorkspaceNativeReference._is_native(value, CodeType)
            else value
            for value in FlextInfraWorkspaceNativeReference._native_code_constants(code)
        )
        return code.replace(co_filename=filename, co_consts=constants)

    @staticmethod
    def _source_path(
        source: Path,
        paths: Sequence[tuple[Path, Path]],
    ) -> Path:
        """Translate a source path through the authenticated staging roots.

        Returns:
            Its original source path, or the unchanged unstaged path.

        """
        for staged, original in paths:
            if source.is_relative_to(staged):
                return original / source.relative_to(staged)
        return source

    @classmethod
    def _code_locations(cls, code: t.Infra.NativeCode) -> tuple[t.JsonValue, ...]:
        """Retain flat locations for every exact native code unit in co_consts.

        Returns:
            Structural constant paths and complete original native positions.

        """
        pending: list[tuple[tuple[int, ...], t.Infra.NativeCode]] = [((), code)]
        locations: list[t.JsonValue] = []
        while pending:
            position, unit = pending.pop()
            locations.append([
                list(position),
                unit.co_qualname,
                unit.co_filename,
                unit.co_firstlineno,
                b64encode(unit.co_linetable).decode("ascii"),
                b64encode(unit.co_exceptiontable).decode("ascii"),
            ])
            pending.extend(
                ((*position, index), child)
                for index, child in enumerate(cls._native_code_constants(unit))
                if cls._is_native(child, CodeType)
            )
        return tuple(locations)

    @classmethod
    def capture(
        cls,
        names: Sequence[str | p.Infra.SourceClassReference],
        *,
        paths: Sequence[tuple[Path, Path]] = (),
    ) -> p.Result[p.Infra.NativeImportObservation]:
        """Observe one native epoch using its own physical source witnesses.

        Returns:
            The observation or its first source/provenance failure.

        """
        return cls._capture(names, paths=paths)

    @classmethod
    def _module_generated_owners(
        cls,
        context: p.Infra.NativeObservationContext,
        name: str,
        namespace: Mapping[str, t.Infra.NativeOperand],
    ) -> None:
        """Retain actual generated function receivers from an elected namespace."""
        for attribute, member in namespace.items():
            if (
                cls._is_native(member, FunctionType)
                and member.__code__.co_filename.startswith("<")
                and not member.__code__.co_filename.startswith("<frozen ")
                and (
                    id(member) not in context.generated_owners
                    or context.generated_owners[id(member)][2] is None
                )
            ):
                context.generated_owners[id(member)] = (name, attribute, None)
            elif cls._is_class(member):
                supplier = cls._type_attr("__module__", member, type(member))
                if type(supplier) is str:
                    cls._remember_generated_descriptors(
                        member, supplier, context.generated_owners
                    )

    @classmethod
    def _namespace_functions(
        cls,
        namespace: Mapping[str, t.Infra.NativeOperand],
    ) -> Sequence[t.Infra.NativeOperand]:
        """Collect functions from the elected module and its raw class namespaces.

        Returns:
            Functions and native function wrappers in their original inventory order.

        """
        functions: list[t.Infra.NativeOperand] = [
            value for value in namespace.values() if type(value) is FunctionType
        ]
        functions.extend(
            member.__func__ if cls._is_function_binding(member) else member
            for value in namespace.values()
            if cls._is_class(value)
            for member in cls._class_namespace(value).values()
            if type(member) is FunctionType or cls._is_function_binding(member)
        )
        return functions

    @classmethod
    def _mutable_module_globals(
        cls,
        namespace: Mapping[str, t.Infra.NativeOperand],
        instructions: t.Infra.NativeInstructionFacts,
    ) -> set[str]:
        """Elect globals written by the namespace's actual native functions.

        Returns:
            Global names assigned by the original ordered function inventory.

        """
        mutable: set[str] = set()
        for function in cls._namespace_functions(namespace):
            if not (
                cls._is_native(function, FunctionType)
                or cls._is_native(function, MethodType)
            ):
                continue
            mutable.update(
                instruction.argval
                for instruction in cls._instructions(function.__code__, instructions)
                if instruction.opname == c.Infra.OpCode.STORE_GLOBAL
            )
        return mutable

    @classmethod
    def _module_inventory(
        cls,
        context: p.Infra.NativeObservationContext,
        name: str,
        namespace: Mapping[str, t.Infra.NativeOperand],
        instructions: t.Infra.NativeInstructionFacts,
    ) -> None:
        """Observe complete-module booleans and enqueue its executable bindings."""
        mutable = cls._mutable_module_globals(namespace, instructions)
        context.evidence.extend(
            m.Infra.NativeBindingEvidence(
                binding=f"{name}::{key}",
                kind="boolean",
                supplier=name,
                name=key,
                qualname=key,
                operands=(
                    (
                        "value",
                        cls._value(value, context=context),
                    ),
                ),
            )
            for key, value in sorted(namespace.items())
            if type(value) is bool and key not in mutable
        )
        context.pending.extend(cls._module_bindings(name, namespace))

    @classmethod
    def _module_bindings(
        cls,
        name: str,
        namespace: Mapping[str, t.Infra.NativeOperand],
    ) -> Sequence[
        tuple[
            str, t.Infra.NativeOperand, str, str, Literal["execution", "storage_type"]
        ]
    ]:
        """Elect a complete module's executable bindings in stable name order.

        Returns:
            Native graph work for every admitted executable binding.

        """
        return tuple(
            (f"{name}::{key}", value, name, "", "execution")
            for key, value in sorted(namespace.items())
            if cls._is_class(value)
            or type(value) is FunctionType
            or type(value) is MethodType
            or cls._native_builtin(value)
            or type(value) is property
            or cls._is_function_binding(value)
            or cls._callable_storage(value)
        )

    @classmethod
    def _nominate_lexical_binding(
        cls,
        context: p.Infra.NativeObservationContext,
        nomination: p.Infra.SourceClassReference,
        module: t.Infra.NativeOperand,
        source: Path,
    ) -> p.Result[bool]:
        """Enqueue the exact declared lexical binding in its elected module.

        Returns:
            Success after the original lexical path has been fully resolved.

        """
        value = module
        qualified = ".".join(nomination.attributes)
        context.supplier, context.owner_source = nomination.target, str(source)
        for index, component in enumerate(nomination.attributes):
            cls._enqueue_lookup_readers(
                context,
                value,
                component,
                f"{nomination.target}::{qualified}.lookup.{index}",
            )
            namespace = next(
                (item for item in cls._receiver_namespaces(value) if component in item),
                None,
            )
            if namespace is None:
                return r[bool].fail(
                    "selected producer binding is absent: "
                    f"{nomination.target}::{qualified}",
                )
            value = cls._lexical_stored_value(value, namespace[component])
        context.pending.append((
            f"{nomination.target}::{qualified}",
            value,
            nomination.target,
            str(source),
            "execution",
        ))
        return r.ok(value=True)

    @classmethod
    def _nominate_module(
        cls,
        context: p.Infra.NativeObservationContext,
        nomination: p.Infra.SourceClassReference,
        instructions: t.Infra.NativeInstructionFacts,
    ) -> p.Result[bool]:
        """Elect one physical module anchor before observing its selected bindings.

        Returns:
            The first election failure or a fully enqueued native nomination.

        """
        name = nomination.target
        module = sys.modules.get(name)
        origin = FlextInfraWorkspaceEnvironmentProvenance.module_source(name)
        if origin.failure:
            return r[bool].from_failure(origin)
        if sys.modules.get(name) is not module:
            return r[bool].fail(
                f"native reference module election changed: {name}",
            )
        anchored = name in context.module_anchors
        selected_origin = cls._source_path(origin.value, context.paths)
        if anchored:
            if (
                context.module_anchors[name] is not module
                or cls._source_path(context.origins[name], context.paths)
                != selected_origin
            ):
                return r[bool].fail(
                    f"native reference module anchor changed: {name}",
                )
            if not nomination.attributes:
                return r.ok(value=True)
        namespace = cls._module_namespace(module)
        cls._module_generated_owners(context, name, namespace)
        context.origins[name] = origin.value
        context.sources.add((name, str(selected_origin), ""))
        if not anchored:
            context.module_anchors[name] = module
            context.evidence.append(
                m.Infra.NativeBindingEvidence.model_validate({
                    "binding": name,
                    "kind": "module",
                    "supplier": name,
                    "name": namespace["__name__"],
                    "qualname": "",
                    "operands": (("module_type", cls._symbol(type(module))),),
                })
            )
        if type(module) is not ModuleType:
            context.pending.append((
                f"{name}.module_type",
                type(module),
                name,
                str(selected_origin),
                "storage_type",
            ))
        if nomination.attributes:
            return cls._nominate_lexical_binding(
                context, nomination, module, selected_origin
            )
        cls._module_inventory(context, name, namespace, instructions)
        return r.ok(value=True)

    @classmethod
    def _executable_binding(cls, value: t.Infra.NativeOperand) -> bool:
        """Classify executable graph members through native storage alone.

        Returns:
            Whether the original native inventory admits the member for traversal.

        """
        return (
            cls._is_class(value)
            or any(
                type(value) is kind
                for kind in (
                    FunctionType,
                    MethodType,
                    property,
                    classmethod,
                    staticmethod,
                )
            )
            or cls._native_builtin(value)
            or cls._callable_storage(value)
        )

    @classmethod
    def _class_declaration(
        cls,
        namespace: Mapping[str, t.Infra.NativeOperand],
        declared: tuple[frozenset[str], ...],
    ) -> dict[str, t.Infra.NativeOperand]:
        """Elect source-declared class data without traversing executable members.

        Returns:
            Ordered native declaration values belonging to the source class body.

        """
        return {
            name: item
            for name, item in sorted(namespace.items())
            if name != "__annotations__"
            and (not declared or name in declared[0])
            and not cls._is_class(item)
            and not cls._callable_storage(item)
            and not (cls._is_native(item, property) or cls._is_function_binding(item))
        }

    @classmethod
    def _enqueue_class_members(
        cls,
        context: p.Infra.NativeObservationContext,
        value: t.Infra.NativeType,
        binding: str,
        identity: tuple[str, str, str, Mapping[str, t.Infra.NativeOperand]],
    ) -> None:
        """Queue executed constructors or retain an existing type's native ancestry."""
        supplier, source, _qualname, namespace = identity
        role = context.role if context.lexical else "execution"
        if role == "execution" and id(value) not in context.expanded_classes:
            context.expanded_classes.add(id(value))
            context.pending.extend(
                (f"{binding}.{key}", item, supplier, source, "execution")
                for key, item in sorted(namespace.items())
                if (not context.lexical or key in {"__new__", "__init__", "__call__"})
                and cls._executable_binding(item)
            )
        context.pending.append((
            f"{binding}.metaclass",
            type(value),
            supplier,
            source,
            role,
        ))
        context.pending.extend(
            (f"{binding}.base.{index}", base, supplier, source, role)
            for index, base in enumerate(
                cls._type_attr("__bases__", value, type(value))
            )
        )

    @classmethod
    def _metadata_type_projections(
        cls,
        function: t.Infra.NativeOperand,
        instructions: t.Infra.NativeInstructionFacts,
    ) -> tuple[tuple[str, str], ...]:
        """Prove direct field-type writes into original metadata aliases.

        Returns:
            Metadata keys and attributes written from the same native field.

        """
        if not cls._is_native(function, FunctionType) or not {
            "metadata",
            "type",
        }.issubset(function.__code__.co_names):
            return ()
        rows: list[tuple[str, t.Infra.NativeOperand]] = []
        positions: dict[int, int] = {}
        for instruction in cls._instructions(function.__code__, instructions):
            positions[instruction.offset] = len(rows)
            if instruction.opname == "LOAD_FAST_LOAD_FAST" and cls._is_operand_tuple(
                instruction.argval
            ):
                rows.extend(("LOAD_FAST", name) for name in instruction.argval)
            elif instruction.opname != "RESUME":
                rows.append((instruction.opname, instruction.argval))
        match rows[:8]:
            case [
                ("BUILD_MAP", 0),
                ("STORE_FAST", result),
                ("LOAD_GLOBAL", source),
                ("LOAD_FAST", _),
                ("CALL", 1),
                ("GET_ITER", _),
                ("FOR_ITER", _),
                ("STORE_FAST", item),
            ] if (
                cls._is_native(result, str)
                and cls._is_native(source, str)
                and cls._is_native(item, str)
                and function.__globals__.get(source) is fields
            ):
                pass
            case _:
                return ()
        projected: list[tuple[str, str]] = []
        for index, row in enumerate(rows):
            attribute = row[1]
            if row[0] != "STORE_ATTR" or not cls._is_native(attribute, str):
                continue
            if rows[index - 6 : index] != [
                ("LOAD_FAST", item),
                ("LOAD_ATTR", "type"),
                ("LOAD_FAST", result),
                ("LOAD_FAST", item),
                ("LOAD_ATTR", "name"),
                ("BINARY_SUBSCR", None),
            ]:
                continue
            gates = tuple(
                position
                for position, instruction in enumerate(rows[:index])
                if instruction[0].startswith("POP_JUMP")
            )
            if (
                tuple(rows[position][0] for position in gates)
                != ("POP_JUMP_IF_TRUE", "POP_JUMP_IF_FALSE")
                or (
                    rows[gates[0] - 3 : gates[0]],
                    rows[gates[1] - 3 : gates[1]],
                    tuple(
                        row for row in rows[:index] if row[0].startswith("STORE_FAST")
                    ),
                )
                != (
                    [
                        ("LOAD_FAST", item),
                        ("LOAD_ATTR", "init"),
                        ("TO_BOOL", None),
                    ],
                    [
                        ("LOAD_FAST", item),
                        ("LOAD_ATTR", "metadata"),
                        ("CONTAINS_OP", 0),
                    ],
                    (("STORE_FAST", result), ("STORE_FAST", item)),
                )
                or not cls._is_native(target := rows[gates[0]][1], int)
                or positions.get(target) != gates[1] - 4
            ):
                continue
            aliases = (
                alias[2][1]
                for start in (gates[1] + 1,)
                if (alias := rows[start : start + 8])[:2]
                == [("LOAD_FAST", item), ("LOAD_ATTR", "metadata")]
                and alias[2][0] == "LOAD_GLOBAL"
                and cls._is_native(alias[2][1], str)
                and alias[3:]
                == [
                    ("BINARY_SUBSCR", None),
                    ("LOAD_FAST", result),
                    ("LOAD_FAST", item),
                    ("LOAD_ATTR", "name"),
                    ("STORE_SUBSCR", None),
                ]
                and alias[2] == rows[gates[1] - 4]
                and (jump := rows[start + 8])[0] == "JUMP_FORWARD"
                and cls._is_native(jump[1], int)
                and positions.get(jump[1]) == index - 6
            )
            projected.extend(
                (key, attribute)
                for name in aliases
                if cls._is_native(key := function.__globals__.get(name), str)
            )
        return tuple(projected)

    @classmethod
    def _dataclass_metadata_writers(
        cls,
        namespace: Mapping[str, t.Infra.NativeOperand],
        instructions: t.Infra.NativeInstructionFacts,
    ) -> tuple[tuple[str, str, t.Infra.NativeOperand], ...]:
        """Elect original projection functions through supplier bindings.

        Returns:
            Proved metadata projections with their exact native writer identities.

        """
        functions = cls._namespace_functions(namespace)
        candidates = [
            *functions,
            *(
                function.__globals__.get(name)
                for function in functions
                if cls._is_native(function, FunctionType)
                for name in function.__code__.co_names
            ),
        ]
        return tuple(
            (key, attribute, function)
            for function in candidates
            for key, attribute in cls._metadata_type_projections(function, instructions)
        )

    @classmethod
    def _dataclass_metadata_evidence(
        cls,
        value: t.Infra.NativeOperand,
        field_type: t.Infra.NativeOperand,
        attribute: str,
        writer: t.Infra.NativeOperand,
        observe: Callable[[t.Infra.NativeOperand], str],
    ) -> str:
        """Preserve storage while projecting only a proved annotation cache.

        Returns:
            Full native metadata storage, without modifying the original object.

        Raises:
            TypeError: A selected projection has no resolved native annotation.

        """
        declaration = cls._class_namespace(type(value))
        declared_fields = declaration.get("__dataclass_fields__")
        if not cls._is_operand_mapping(declared_fields):
            return observe(value)
        declared = next(
            (
                item
                for name, item in declared_fields.items()
                if cls._is_native(name, str) and name == attribute
            ),
            None,
        )
        if not cls._native_type(declared, Field):
            return observe(value)
        default = next(
            stored
            for label, _, stored in cls._instance_storage(declared)
            if label == f"{cls._symbol(Field)}::default"
        )
        if default is not None:
            return observe(value)
        if any(
            base is str or base is ForwardRef
            for base in cls._native_mro(type(field_type))
        ):
            msg = "dataclass metadata projection has an unresolved native annotation"
            raise TypeError(msg)
        observed: list[tuple[str, bool, str]] = []
        for label, present, stored in cls._instance_storage(value):
            if cls._is_operand_mapping(stored):
                payload = tuple(
                    (
                        name,
                        ("field_type_projection", field_type, writer)
                        if cls._is_native(name, str)
                        and name == attribute
                        and (item is None or item is field_type)
                        else item,
                    )
                    for name, item in stored.items()
                )
                observed.append((label, present, observe(payload)))
            else:
                observed.append((
                    label,
                    present,
                    observe(
                        ("field_type_projection", field_type, writer)
                        if label.endswith(f"::{attribute}")
                        and (stored is None or stored is field_type)
                        else stored,
                    ),
                ))
        return dumps(("metadata_storage", cls._symbol(type(value)), observed))

    @classmethod
    def _dataclass_fields_evidence(
        cls,
        declared: t.Infra.NativeOperand,
        namespace: Mapping[str, t.Infra.NativeOperand],
        instructions: t.Infra.NativeInstructionFacts,
        context: p.Infra.NativeObservationContext,
        observe: Callable[[t.Infra.NativeOperand], str],
    ) -> str:
        """Observe every original Field slot and its metadata projection writer.

        Returns:
            Ordered dataclass evidence without copying fields or evaluating hints.

        Raises:
            TypeError: Native field metadata has no original dictionary backing.

        """
        if not cls._is_operand_mapping(declared):
            return observe(declared)
        projections = cls._dataclass_metadata_writers(namespace, instructions)
        observed: list[tuple[str, Sequence[tuple[str, bool, str]]]] = []
        for name, field in declared.items():
            if not cls._is_native(name, str) or not cls._native_type(field, Field):
                return observe(declared)
            slots = cls._instance_storage(field)
            field_type = next(
                value
                for label, _, value in slots
                if label == f"{cls._symbol(Field)}::type"
            )
            enabled = next(
                value
                for label, _, value in slots
                if label == f"{cls._symbol(Field)}::init"
            )
            storage: list[tuple[str, bool, str]] = []
            for label, present, stored in slots:
                if label == f"{cls._symbol(Field)}::metadata" and enabled is True:
                    backing = cls._native_instance_referents(stored)
                    if (
                        not cls._native_type(stored, MappingProxyType)
                        or len(backing) != 1
                        or not cls._is_operand_mapping(backing[0])
                    ):
                        msg = "native field metadata has no original dictionary backing"
                        raise TypeError(msg)
                    metadata: list[tuple[t.Infra.NativeOperand, str]] = []
                    for key, value in backing[0].items():
                        writer = next(
                            (
                                (attribute, function)
                                for selected, attribute, function in projections
                                if cls._is_native(key, str) and selected == key
                            ),
                            None,
                        )
                        if writer is None:
                            metadata.append((key, observe(value)))
                        else:
                            context.references.append((
                                "dataclass_metadata_writer",
                                writer[1],
                            ))
                            context.references.append((
                                "dataclass_metadata_type",
                                type(value),
                            ))
                            metadata.append((
                                key,
                                cls._dataclass_metadata_evidence(
                                    value, field_type, *writer, observe
                                ),
                            ))
                    storage.append((label, present, dumps(metadata)))
                else:
                    storage.append((label, present, observe(stored)))
            observed.append((name, storage))
        return dumps(observed)

    @classmethod
    def _capture_class_body(
        cls,
        context: p.Infra.NativeObservationContext,
        value: t.Infra.NativeType,
        binding: str,
        identity: tuple[str, str, str, Mapping[str, t.Infra.NativeOperand]],
        instructions: t.Infra.NativeInstructionFacts,
    ) -> p.Result[bool]:
        """Observe a source class body before enqueuing its executable children.

        Returns:
            The first declaration failure or the complete native class evidence.

        """
        supplier, source, qualname, namespace = identity
        if context.lexical and context.role == "storage_type":
            context.evidence.append(
                m.Infra.NativeBindingEvidence(
                    binding=binding,
                    kind="class_metadata",
                    supplier=supplier,
                    name=cls._type_attr("__name__", value, type(value)),
                    qualname=qualname,
                    operands=(
                        ("metaclass", cls._symbol(type(value))),
                        (
                            "bases",
                            dumps(
                                tuple(
                                    cls._symbol(base)
                                    for base in cls._type_attr(
                                        "__bases__", value, type(value)
                                    )
                                )
                            ),
                        ),
                    ),
                )
            )
            cls._enqueue_class_members(context, value, binding, identity)
            return r.ok(value=True)
        declarations = cls._declared_class_names(supplier, qualname, namespace, context)
        if declarations.failure:
            return r[bool].from_failure(declarations)
        declaration = cls._class_declaration(namespace, declarations.value)
        writers = cls._class_state_writers(
            value,
            namespace,
            frozenset(declaration),
            instructions,
            cls._namespace_functions(cls._module_namespace(sys.modules[supplier])),
        )
        operational = frozenset(name for _, _, fields in writers for name in fields)
        context.pending.extend(
            (f"{binding}.{name}", writer, supplier, source, "execution")
            for name, writer, _ in writers
        )
        observe_value = partial(
            cls._value,
            context=context,
            binding=context.binding_context,
        )
        # These are compiler outputs under observation, never expected inputs.
        # The isolated import supplies their independent expected values.
        generated_data = tuple(
            (
                name,
                cls._dataclass_fields_evidence(
                    namespace[name],
                    cls._module_namespace(sys.modules[supplier]),
                    instructions,
                    context,
                    partial(observe_value, construction=True),
                )
                if name == "__dataclass_fields__"
                else observe_value(namespace[name], construction=True),
            )
            for name in ("__dataclass_fields__", "__dataclass_params__")
            if name in namespace
        )
        # Publication is another observed input, compared with the independent
        # import; factory-local classes may legitimately have no lexical binding.
        publication: t.Infra.NativeOperand = sys.modules[supplier]
        publication_present = True
        for component in qualname.split("."):
            publication_scope: Mapping[str, t.Infra.NativeOperand] = (
                cls._module_namespace(publication)
                if type(publication) is ModuleType
                else cls._class_namespace(publication)
                if cls._is_class(publication)
                else {}
            )
            if component not in publication_scope:
                publication_present = False
                break
            publication = publication_scope[component]
        context.evidence.append(
            m.Infra.NativeBindingEvidence(
                binding=binding,
                kind="class",
                supplier=supplier,
                name=cls._type_attr("__name__", value, type(value)),
                qualname=qualname,
                operands=(
                    (
                        "supplier_publication",
                        dumps((
                            publication_present,
                            publication_present and publication is value,
                        )),
                    ),
                    ("metaclass", cls._symbol(type(value))),
                    (
                        "bases",
                        dumps(
                            tuple(
                                cls._symbol(base)
                                for base in cls._type_attr(
                                    "__bases__", value, type(value)
                                )
                            )
                        ),
                    ),
                    (
                        "annotations",
                        observe_value(
                            namespace.get("__annotations__", {}), construction=True
                        ),
                    ),
                    ("slots", observe_value(namespace.get("__slots__"))),
                    (
                        "declaration",
                        dumps(
                            tuple(
                                (name, observe_value(item))
                                for name, item in declaration.items()
                                if name not in operational
                            )
                        ),
                    ),
                    ("generated_data", dumps(generated_data)),
                ),
            )
        )
        cls._enqueue_class_members(context, value, binding, identity)
        return r.ok(value=True)

    @classmethod
    def _capture_class(
        cls,
        context: p.Infra.NativeObservationContext,
        value: t.Infra.NativeType,
        binding: str,
        instructions: t.Infra.NativeInstructionFacts,
    ) -> p.Result[bool]:
        """Authenticate a class supplier before observing its source declaration.

        Returns:
            The first supplier failure or a fully observed native class.

        """
        namespace = cls._class_namespace(value)
        supplier = cls._type_attr("__module__", value, type(value))
        if type(supplier) is not str:
            return r[bool].fail(
                f"producer class has no native source supplier: {binding}",
            )
        cls._remember_generated_descriptors(value, supplier, context.generated_owners)
        origin = context.origins.get(supplier)
        if origin is None:
            observed = FlextInfraWorkspaceEnvironmentProvenance.module_source(supplier)
            if observed.failure:
                return r[bool].from_failure(observed)
            origin = context.origins[supplier] = observed.value
        source = str(cls._source_path(origin, context.paths))
        qualname = cls._type_attr("__qualname__", value, type(value))
        if type(qualname) is not str:
            return r[bool].fail(
                f"producer class has no native qualified name: {binding}",
            )
        context.sources.add((f"{supplier}::{qualname}", source, ""))
        return cls._capture_class_body(
            context,
            value,
            binding,
            (supplier, source, qualname, namespace),
            instructions,
        )

    @classmethod
    def _capture_function_binding(
        cls,
        context: p.Infra.NativeObservationContext,
        value: p.Infra.FunctionDescriptor,
    ) -> p.Result[bool]:
        """Observe an exact classmethod or staticmethod and enqueue its function.

        Returns:
            The original category evidence or its first native failure.

        """
        function = value.__func__
        context.evidence.append(
            m.Infra.NativeBindingEvidence(
                binding=context.binding,
                kind=cls._type_attr("__name__", type(value), type(type(value))),
                supplier=context.supplier,
                name="",
                qualname="",
                operands=(("function", cls._symbol(function)),),
            ),
        )
        context.pending.append((
            f"{context.binding}.function",
            function,
            context.supplier,
            context.owner_source,
            context.role if context.lexical else "execution",
        ))
        return r.ok(value=True)

    @classmethod
    def _capture_bound_method(
        cls,
        context: p.Infra.NativeObservationContext,
        value: MethodType,
        instructions: t.Infra.NativeInstructionFacts,
    ) -> p.Result[bool]:
        """Observe a bound method before its function and class receiver.

        Returns:
            The original category evidence or its first native failure.

        """
        context.evidence.append(
            m.Infra.NativeBindingEvidence(
                binding=context.binding,
                kind=(
                    "bound_method_metadata"
                    if context.lexical and context.role == "storage_type"
                    else "bound_method"
                ),
                supplier=context.supplier,
                name=value.__func__.__name__,
                qualname=value.__func__.__qualname__,
                operands=(("receiver", cls._symbol(value.__self__)),),
            )
        )
        context.pending.append((
            f"{context.binding}.function",
            value.__func__,
            context.supplier,
            context.owner_source,
            context.role if context.lexical else "execution",
        ))
        if cls._is_class(value.__self__):
            context.pending.append((
                f"{context.binding}.receiver",
                value.__self__,
                context.supplier,
                context.owner_source,
                "storage_type",
            ))
        if (context.lexical and context.role == "storage_type") or not cls._is_native(
            value.__func__, FunctionType
        ):
            return r.ok(value=True)
        facts = cls._capture_function_source(context, value.__func__)
        if facts.failure:
            return r[bool].from_failure(facts)
        return cls._function_attribute_edges(
            context, facts.value, instructions, bound_receiver=value.__self__
        )

    @classmethod
    def _capture_property(
        cls,
        context: p.Infra.NativeObservationContext,
        value: property,
    ) -> p.Result[bool]:
        """Observe property accessor presence before queuing actual accessors.

        Returns:
            The original category evidence or its first native failure.

        """
        context.evidence.append(
            m.Infra.NativeBindingEvidence(
                binding=context.binding,
                kind="property",
                supplier=context.supplier,
                name="",
                qualname="",
                operands=tuple(
                    (name, str(accessor is not None))
                    for name, accessor in (
                        ("get", value.fget),
                        ("set", value.fset),
                        ("delete", value.fdel),
                    )
                ),
            ),
        )
        context.pending.extend(
            (
                f"{context.binding}.{name}",
                accessor,
                context.supplier,
                context.owner_source,
                "storage_type" if context.lexical else "execution",
            )
            for name, accessor in (
                ("get", value.fget),
                ("set", value.fset),
                ("delete", value.fdel),
            )
            if accessor is not None
        )
        return r.ok(value=True)

    @classmethod
    def _capture_descriptor(
        cls,
        context: p.Infra.NativeObservationContext,
        value: t.Infra.NativeDescriptor,
    ) -> p.Result[bool]:
        """Authenticate a native descriptor supplier and enqueue its actual owner.

        Returns:
            The original category evidence or its first native failure.

        """
        owner = value.__objclass__
        actual_supplier = cls._type_attr("__module__", owner, type(owner))
        if type(actual_supplier) is not str:
            return r[bool].fail(
                f"native descriptor owner has no source supplier: {context.binding}",
            )
        elected = FlextInfraWorkspaceEnvironmentProvenance.module_source(
            actual_supplier,
        )
        if elected.failure:
            return r[bool].from_failure(elected)
        context.sources.add((
            f"{actual_supplier}::{value.__qualname__}",
            str(cls._source_path(elected.value, context.paths)),
            "",
        ))
        context.evidence.append(
            m.Infra.NativeBindingEvidence(
                binding=context.binding,
                kind=cls._type_attr("__name__", type(value), type(type(value))),
                supplier=actual_supplier,
                name=value.__name__,
                qualname=value.__qualname__,
                operands=(("receiver", cls._symbol(owner)),),
            ),
        )
        context.pending.append((
            f"{context.binding}.receiver",
            owner,
            actual_supplier,
            context.owner_source,
            "storage_type",
        ))
        return r.ok(value=True)

    @classmethod
    def _capture_generic_alias(
        cls,
        context: p.Infra.NativeObservationContext,
        value: t.Infra.NativeOperand,
    ) -> p.Result[bool]:
        """Observe native alias construction and its actual executable operands.

        Returns:
            The original category evidence or its first native failure.

        """
        observe_value = partial(
            cls._value, context=context, binding=context.binding_context
        )
        context.evidence.append(
            m.Infra.NativeBindingEvidence(
                binding=context.binding,
                kind="generic_alias",
                supplier="types",
                name="",
                qualname="",
                operands=(
                    (
                        "alias",
                        observe_value(value, construction=True),
                    ),
                ),
            ),
        )
        context.pending.extend(
            (edge, item, context.supplier, context.owner_source, role)
            for edge, item, role in cls._executable_operands(
                context.binding, value, role=context.role
            )
        )
        return r.ok(value=True)

    @classmethod
    def _capture_wrapper(
        cls,
        context: p.Infra.NativeObservationContext,
        value: t.Infra.NativeOperand,
        kind: str,
        wrapper_kind: str,
    ) -> p.Result[bool]:
        """Authenticate a native wrapper, its storage and its actual wrapped function.

        Returns:
            The original category evidence or its first native failure.

        """
        observe_value = partial(
            cls._value, context=context, binding=context.binding_context
        )
        parts = cls._native_wrapper_parts(value, wrapper_kind, context.binding)
        if parts.failure:
            return r[bool].from_failure(parts)
        function, attributes, arguments = parts.value
        operands = [
            ("function", observe_value(function, construction=True)),
            ("attributes", observe_value(attributes, construction=True)),
        ]
        operational = ()
        for attribute, stored in arguments:
            operands.append((
                attribute,
                observe_value(
                    stored,
                    construction=True,
                    binding=(
                        f"{context.incoming}.{attribute}; body={context.binding}; "
                        f"supplier={context.supplier}; "
                        f"callable={cls._symbol(function)}"
                    ),
                ),
            ))
            context.pending.extend(
                (
                    operand_binding,
                    item,
                    context.supplier,
                    context.owner_source,
                    role,
                )
                for operand_binding, item, role in cls._executable_operands(
                    f"{context.binding}.{attribute}",
                    stored,
                )
            )
        if wrapper_kind != "partial":
            cache_state = cls._native_cache_state(value)
            if cache_state.failure:
                return r[bool].from_failure(cache_state)
            operational = (("cache", cache_state.value),)
        context.evidence.append(
            m.Infra.NativeBindingEvidence.model_validate({
                "binding": context.binding,
                "kind": f"{kind}:{wrapper_kind}",
                "supplier": "_functools",
                "name": attributes.get("__name__", ""),
                "qualname": attributes.get("__qualname__", ""),
                "operands": tuple(operands),
                "operational": operational,
            }),
        )
        context.pending.append((
            f"{context.binding}.native_function",
            function,
            context.supplier,
            context.owner_source,
            "execution",
        ))
        context.pending.extend(
            (
                f"{context.binding}.attributes.{key}",
                item,
                context.supplier,
                context.owner_source,
                "storage_type",
            )
            for key, item in sorted(attributes.items())
            if cls._is_class(item)
            or type(item) is FunctionType
            or cls._native_builtin(item)
            or cls._native_wrapper_kind(item) is not None
            if not context.lexical or key == "__wrapped__"
        )
        return r.ok(value=True)

    @classmethod
    def _capture_native_callable(
        cls,
        context: p.Infra.NativeObservationContext,
        value: t.Infra.NativeOperand,
        kind: str,
    ) -> p.Result[bool]:
        """Observe native callable storage, registered callbacks and receiver inputs.

        Receiver failures retain their exception and gain only stored graph context.

        Returns:
            The original category evidence or its first native failure.

        """
        if type(value) is ReferenceType:
            return cls._capture_weak_reference(context, value)
        if cls._native_callable_instance(value) or cls._python_callable_instance(value):
            return cls._capture_callable_instance(context, value)
        native_builtin = value if cls._native_builtin(value) else None
        origin = cls._native_callable_origin(context, value, native_builtin)
        if origin.failure:
            return r[bool].from_failure(origin)
        actual_supplier, native_name, qualified = origin.value
        receiver_operands: tuple[tuple[str, str], ...] = ()
        receiver_operational: tuple[tuple[str, str], ...] = ()
        if native_builtin is not None:
            receiver_operands, receiver_operational = cls._receiver_evidence(
                context, native_builtin, origin.value
            )
        context.evidence.append(
            m.Infra.NativeBindingEvidence(
                binding=context.binding,
                kind=kind,
                supplier=actual_supplier,
                name=native_name,
                qualname=qualified,
                operands=receiver_operands,
                operational=receiver_operational,
            ),
        )
        return r.ok(value=True)

    @classmethod
    def _capture_weak_reference(
        cls,
        context: p.Infra.NativeObservationContext,
        value: Callable[[], t.Infra.NativeOperand | None],
    ) -> p.Result[bool]:
        """Observe an exact interpreter weak reference without keeping it alive.

        Calling it only dereferences it natively; a live executable referent
        continues the graph as its own edge, while data referents (registries,
        self references) end here.

        Returns:
            Success after the weak-reference evidence is recorded.

        """
        referent = value()
        context.evidence.append(
            m.Infra.NativeBindingEvidence(
                binding=context.binding,
                kind="weak_reference",
                supplier="weakref",
                name="ref",
                qualname="ReferenceType",
                operands=(("referent", "dead" if referent is None else "live"),),
            ),
        )
        if referent is not None and cls._executable_binding(referent):
            context.pending.append((
                f"{context.binding}.referent",
                referent,
                context.supplier,
                context.owner_source,
                "execution",
            ))
        return r.ok(value=True)

    @classmethod
    def _capture_callable_instance(
        cls,
        context: p.Infra.NativeObservationContext,
        value: t.Infra.NativeOperand,
    ) -> p.Result[bool]:
        """Observe a callable instance through its storage and native class.

        Returns:
            Success after the callable-instance evidence is recorded.

        """
        native = type(value)
        context.evidence.append(
            m.Infra.NativeBindingEvidence(
                binding=context.binding,
                kind="callable_instance",
                supplier=vars(type)["__module__"].__get__(native, type(native)),
                name=vars(type)["__name__"].__get__(native, type(native)),
                qualname=vars(type)["__qualname__"].__get__(native, type(native)),
                operands=(
                    (
                        "storage",
                        cls._value(
                            value,
                            construction=True,
                            context=context,
                            binding=context.binding_context,
                        ),
                    ),
                ),
            ),
        )
        context.pending.append((
            f"{context.binding}.native_class",
            native,
            context.supplier,
            context.owner_source,
            "execution",
        ))
        return r.ok(value=True)

    @classmethod
    def _native_callable_origin(
        cls,
        context: p.Infra.NativeObservationContext,
        value: t.Infra.NativeOperand,
        native_builtin: t.Infra.NativeBuiltinCallable | None,
    ) -> p.Result[tuple[str, str, str]]:
        """Elect the actual supplier of a native callable and record its source.

        Returns:
            Supplier, name and qualified name, or the first admission failure.

        """
        result_type = r[tuple[str, str, str]]
        if native_builtin is None:
            extension = cls._extension_callback(value, context.binding)
            if extension.failure:
                return result_type.fail(
                    f"{extension.error}; binding={context.binding}; "
                    f"binding_supplier={context.supplier}; "
                    f"native_type={cls._symbol(type(value))}; "
                    f"native_ancestry={
                        tuple(
                            cls._symbol(owner) for owner in cls._native_mro(type(value))
                        )
                    }"
                )
            actual_supplier, native_name, qualified = extension.value
        else:
            actual_supplier, _, qualified = cls._symbol(native_builtin).partition("::")
            native_name = native_builtin.__name__
        origin = FlextInfraWorkspaceEnvironmentProvenance.module_source(
            actual_supplier,
        )
        if origin.failure:
            return result_type.from_failure(origin)
        context.sources.add((
            f"{actual_supplier}::{qualified}",
            str(cls._source_path(origin.value, context.paths)),
            "",
        ))
        return result_type.ok((actual_supplier, native_name, qualified))

    @classmethod
    def _receiver_evidence(
        cls,
        context: p.Infra.NativeObservationContext,
        native_builtin: t.Infra.NativeBuiltinCallable,
        origin: tuple[str, str, str],
    ) -> tuple[tuple[tuple[str, str], ...], tuple[tuple[str, str], ...]]:
        """Observe the receiver a native builtin is bound to.

        Receiver failures retain their exception and gain only stored graph context.

        Returns:
            The receiver operands and operational identities.

        Raises:
            ValueError: If the receiver cannot be observed as a native input.

        """
        actual_supplier, native_name, qualified = origin
        receiver = native_builtin.__self__
        if cls._native_iterator_receiver(native_builtin):
            receiver_inputs = cls._native_instance_referents(receiver)
            operands = (
                ("receiver_type", cls._symbol(type(receiver))),
                (
                    "receiver_inputs",
                    cls._value(
                        receiver_inputs,
                        construction=True,
                        context=context,
                        binding=context.binding_context,
                    ),
                ),
            )
            context.pending.append((
                f"{context.binding}.receiver_type",
                type(receiver),
                actual_supplier,
                context.owner_source,
                "storage_type",
            ))
            context.pending.extend(
                (edge, item, actual_supplier, context.owner_source, role)
                for edge, item, role in cls._executable_operands(
                    f"{context.binding}.receiver_inputs", receiver_inputs
                )
            )
            return (
                operands,
                (("receiver", dumps((cls._symbol(type(receiver)), id(receiver)))),),
            )
        try:
            observed = cls._value(
                receiver,
                construction=True,
                context=context,
                binding=(
                    f"{context.binding}; supplier={actual_supplier}; "
                    f"method={native_name}"
                ),
            )
        except ValueError as error:
            BaseException.add_note(
                error,
                cls._receiver_failure_note(
                    context, actual_supplier, native_name, qualified
                ),
            )
            raise
        return (("receiver", observed),), ()

    @staticmethod
    def _receiver_failure_note(
        context: p.Infra.NativeObservationContext,
        supplier: str,
        native_name: str,
        qualified: str,
    ) -> str:
        """Describe the stored ownership graph around a failed receiver.

        Returns:
            The ownership context note, leaf edge first.

        """
        breadcrumb: list[str] = []
        edge = context.incoming
        while edge and edge not in breadcrumb:
            breadcrumb.append(edge)
            parent = edge.partition(".")[0]
            if not parent.startswith("@"):
                break
            edge = next(
                (alias for alias, target in context.edges.items() if target == parent),
                "",
            )
        return "native receiver ownership context: " + dumps({
            "incoming": context.incoming,
            "binding_context": context.binding_context,
            "supplier": context.supplier,
            "owner_source": context.owner_source,
            "role": context.role,
            "native_supplier": supplier,
            "native_method": native_name,
            "native_qualname": qualified,
            "ownership_edges_leaf_first": breadcrumb,
        })

    @classmethod
    def _receiver_path(
        cls, supplier: str, receiver: t.Infra.NativeType
    ) -> p.Result[str]:
        """Name a generated receiver by the lexical path that resolves to it.

        The qualified name is the path when it resolves to this exact class;
        a tuple built as ``Alias = namedtuple("Name", ...)`` resolves only
        through its unique module alias.

        Returns:
            The module-relative path the receipt re-resolves to this receiver.

        """
        module = sys.modules.get(supplier)
        if type(module) is not ModuleType:
            return r[str].fail(f"generated receiver supplier is not loaded: {supplier}")
        if not cls._is_class(receiver):
            return r[str].fail(f"generated receiver is not a native class: {supplier}")
        namespace = cls._module_namespace(module)
        qualified = cls._type_attr("__qualname__", receiver, type(receiver))
        resolved: p.AttributeProbe | None = module
        for component in qualified.split("."):
            scope = (
                cls._module_namespace(resolved)
                if type(resolved) is ModuleType
                else cls._class_namespace(resolved)
                if cls._is_class(resolved)
                else {}
            )
            resolved = scope.get(component)
        if resolved is receiver:
            return r.ok(qualified)
        aliases = sorted(
            name for name, value in namespace.items() if value is receiver
        ) or sorted(
            f"{name}.<base:{index}>"
            for name, value in namespace.items()
            if type(value) is type
            for index, base in enumerate(vars(type)["__bases__"].__get__(value, type))
            if base is receiver
        )
        if len(aliases) != 1:
            return r[str].fail(
                f"generated receiver has no unique lexical path: {supplier}::"
                f"{qualified}; aliases={aliases[:8]}"
            )
        return r.ok(aliases[0])

    @classmethod
    def _generated_function_source(
        cls,
        context: p.Infra.NativeObservationContext,
        value: FunctionType,
    ) -> p.Result[tuple[str, tuple[tuple[str, str], ...]]]:
        """Observe the registered supplier and receiver without replaying a compiler.

        Returns:
            The actual binding identities, pending independent cold authentication.

        """
        result_type = r[tuple[str, tuple[tuple[str, str], ...]]]
        owner = context.generated_owners.get(id(value))
        if owner is None:
            return result_type.fail(
                "generated function has no physical source owner: "
                f"{context.binding_context}"
            )
        supplier, attribute, receiver = owner
        if receiver is not None and not cls._is_class(receiver):
            return result_type.fail(
                f"generated receiver is not a native class: {context.binding}"
            )
        receiver_path = (
            r.ok("") if receiver is None else cls._receiver_path(supplier, receiver)
        )
        if receiver_path.failure:
            return result_type.from_failure(receiver_path)
        return result_type.ok((
            supplier,
            (
                ("generated_attribute", attribute),
                ("generated_receiver", receiver_path.value),
            ),
        ))

    @classmethod
    def _capture_function_source(
        cls,
        context: p.Infra.NativeObservationContext,
        value: FunctionType,
    ) -> p.Result[p.Infra.NativeFunctionObservationContext]:
        """Elect the actual function source before inspecting executable operands.

        Returns:
            Complete native function/source facts, or the first source refusal.

        """
        code = cls._relocate_code(value.__code__, context.paths)
        generated = code.co_filename.startswith(
            "<"
        ) and not code.co_filename.startswith("<frozen ")
        generated_operands: tuple[tuple[str, str], ...] = ()
        if generated:
            compiled = cls._generated_function_source(context, value)
            if compiled.failure:
                return r[p.Infra.NativeFunctionObservationContext].from_failure(
                    compiled
                )
            actual_supplier, generated_operands = compiled.value
        else:
            actual_supplier = value.__globals__.get("__name__")
            if type(actual_supplier) is not str:
                return r[p.Infra.NativeFunctionObservationContext].fail(
                    f"producer globals have no supplier identity: {context.binding}",
                )
            module = sys.modules.get(actual_supplier)
            if module is None or (
                not generated and value.__globals__ is not cls._module_namespace(module)
            ):
                return r[p.Infra.NativeFunctionObservationContext].fail(
                    f"producer globals have no native supplier: {context.binding}",
                )
        origin = context.origins.get(actual_supplier)
        if origin is None:
            observed = FlextInfraWorkspaceEnvironmentProvenance.module_source(
                actual_supplier,
            )
            if observed.failure:
                return r[p.Infra.NativeFunctionObservationContext].from_failure(
                    observed
                )
            origin = context.origins[actual_supplier] = observed.value
        supplier_namespace = cls._module_namespace(sys.modules[actual_supplier])
        supplier_spec = supplier_namespace["__spec__"]
        if not cls._is_native(supplier_spec, ModuleSpec):
            return r[p.Infra.NativeFunctionObservationContext].fail(
                f"producer native supplier has no module spec: {actual_supplier}"
            )
        # A physical function is named by its compiled qualified name: library
        # code may rewrite ``__qualname__`` (attrs re-labels ``evolve`` for each
        # class it serves), which would make the source epoch process-local.
        context.sources.add((
            (
                f"{actual_supplier}::"
                f"{value.__qualname__ if generated else code.co_qualname}"
            ),
            str(cls._source_path(origin, context.paths))
            if generated or supplier_spec.origin == "frozen"
            else code.co_filename,
            context.owner_source if generated else "",
        ))
        return r.ok(
            m.Infra.NativeFunctionObservationContext(
                value=(value,),
                code=code,
                supplier=actual_supplier,
                origin=origin,
                generated=generated,
                generated_operands=generated_operands,
            )
        )

    @classmethod
    def _function_namespaces(
        cls,
        context: p.Infra.NativeObservationContext,
        facts: p.Infra.NativeFunctionObservationContext,
        instructions: t.Infra.NativeInstructionFacts,
    ) -> p.Infra.NativeFunctionObservationContext:
        """Observe actual closure, globals and builtins before lexical expansion.

        Returns:
            The updated function observation context.

        """
        nonlocals_update = dict(facts.nonlocals)
        nonlocals_update.update(
            (name, cell.cell_contents)
            for name, cell in cls._function_cells(facts.value[0]).items()
        )
        facts = facts.model_copy(update={"nonlocals": nonlocals_update})
        global_namespace = facts.value[0].__globals__
        # The native function slot retains its actual builtins dictionary.
        builtin_slot: p.Infra.NativeStorageSlot[dict[str, t.Infra.NativeOperand]] = (
            vars(FunctionType)["__builtins__"]
        )
        builtin_namespace = builtin_slot.__get__(facts.value[0], FunctionType)
        for namespace_name, namespace in (
            ("globals", global_namespace),
            ("builtins", builtin_namespace),
        ):
            if type(namespace) is not dict:
                context.pending.append((
                    f"{context.binding}.{namespace_name}.type",
                    type(namespace),
                    facts.supplier,
                    context.owner_source,
                    "storage_type",
                ))
        global_names = {
            instruction.argval
            for instruction in cls._instructions(facts.code, instructions)
            if instruction.opname == c.Infra.OpCode.LOAD_GLOBAL
            and isinstance(instruction.argval, str)
        }
        native_getitem: Callable[
            [dict[str, t.Infra.NativeOperand], str], t.Infra.NativeOperand
        ] = vars(dict)["__getitem__"]
        native_contains: Callable[[dict[str, t.Infra.NativeOperand], str], bool] = vars(
            dict
        )["__contains__"]
        global_bindings_update = dict(facts.global_bindings)
        global_bindings_update.update({
            name: (
                native_getitem(global_namespace, name)
                if native_contains(global_namespace, name)
                else native_getitem(builtin_namespace, name)
            )
            for name in sorted(global_names)
            if native_contains(global_namespace, name)
            or native_contains(builtin_namespace, name)
        })
        facts = facts.model_copy(update={"global_bindings": global_bindings_update})
        facts.operational_globals = frozenset(
            instruction.argval
            for unit in cls._code_units(facts.code)
            if not facts.global_bindings.keys().isdisjoint(unit.co_names)
            for instruction in cls._instructions(unit, instructions)
            if instruction.opname in {"STORE_GLOBAL", "DELETE_GLOBAL"}
            and isinstance(instruction.argval, str)
        )

        return facts

    @classmethod
    def _function_class_roots(
        cls,
        facts: p.Infra.NativeFunctionObservationContext,
    ) -> list[t.Infra.NativeType]:
        """Elect lexical and globally retained classes in the original native order.

        Returns:
            The original ordered class roots for native descriptor traversal.

        """
        class_roots = [
            item
            for item in tuple(facts.global_bindings.values())
            if cls._is_class(item)
        ]
        lexical = sys.modules.get(facts.supplier)
        for component in facts.code.co_qualname.split(".")[:-1]:
            namespace: Mapping[str, t.Infra.NativeOperand] = (
                cls._class_namespace(lexical)
                if cls._is_class(lexical)
                else vars(lexical)
                if type(lexical) is ModuleType
                else {}
            )
            lexical = namespace.get(component)
            if cls._is_class(lexical):
                class_roots.append(lexical)
        return class_roots

    @classmethod
    def _function_descriptor_edges(
        cls,
        context: p.Infra.NativeObservationContext,
        facts: p.Infra.NativeFunctionObservationContext,
    ) -> None:
        """Queue native descriptor identities through actual lexical class ancestry."""
        class_roots = cls._function_class_roots(facts)
        inspected: set[int] = set()
        while class_roots:
            owner = class_roots.pop()
            if id(owner) in inspected:
                continue
            inspected.add(id(owner))
            resolved_names: set[str] = set()
            for ancestor in cls._native_mro(owner):
                namespace = cls._class_namespace(ancestor)
                for name in facts.code.co_names:
                    if name in resolved_names or name not in namespace:
                        continue
                    resolved_names.add(name)
                    item = namespace.get(name)
                    if cls._is_class(item):
                        class_roots.append(item)
                    elif cls._callable_operand(item):
                        context.pending.append((
                            f"{context.binding}.descriptor.{cls._symbol(ancestor)}.{name}",
                            item,
                            facts.supplier,
                            str(cls._source_path(facts.origin, context.paths)),
                            "execution",
                        ))

    @classmethod
    def _enqueue_function_operands(
        cls,
        context: p.Infra.NativeObservationContext,
        facts: p.Infra.NativeFunctionObservationContext,
    ) -> None:
        """Queue actual globals, defaults and closure operands in original order."""
        context.pending.extend(
            (
                f"{context.binding}.global.{name}",
                item,
                facts.supplier,
                context.owner_source,
                "storage_type" if cls._is_class(item) else "execution",
            )
            for name, item in facts.global_bindings.items()
            if item is not None
            and (
                cls._is_class(item)
                or type(item) in {FunctionType, MethodType}
                or cls._native_builtin(item)
                or cls._callable_storage(item)
            )
        )
        context.pending.extend(
            (operand_binding, item, facts.supplier, context.owner_source, role)
            for label, stored in (
                ("defaults", facts.value[0].__defaults__),
                ("keyword_defaults", facts.value[0].__kwdefaults__),
                ("closure", facts.nonlocals),
            )
            for operand_binding, item, role in cls._executable_operands(
                f"{context.binding}.{label}",
                stored,
            )
        )

    @classmethod
    def _capture_function_evidence(
        cls,
        context: p.Infra.NativeObservationContext,
        facts: p.Infra.NativeFunctionObservationContext,
        kind: str,
    ) -> None:
        """Record complete function evidence after expanding its native graph.

        Raises:
            TypeError: Generated globals have foreign storage or non-string keys.

        """
        observe_value = partial(
            cls._value, context=context, binding=context.binding_context
        )
        function = facts.value[0]
        wrapped = vars(function).get("__wrapped__")
        globals_owner = cls._module_namespace(sys.modules[facts.supplier])
        builtin_slot: p.Infra.NativeStorageSlot[dict[str, t.Infra.NativeOperand]] = (
            vars(FunctionType)["__builtins__"]
        )
        builtins = builtin_slot.__get__(function, FunctionType)
        native_builtins = cls._module_namespace(sys.modules["builtins"])
        if facts.generated and (
            type(function.__globals__) is not dict
            or any(type(name) is not str for name in function.__globals__)
        ):
            msg = "generated globals require native string-keyed storage"
            raise TypeError(msg)
        generated_storage = (
            (
                (
                    "generated_globals",
                    dumps(("module", facts.supplier))
                    if function.__globals__ is globals_owner
                    else dumps(
                        tuple(
                            (
                                name,
                                observe_value(
                                    item,
                                    construction=name != "__builtins__",
                                ),
                            )
                            for name, item in sorted(function.__globals__.items())
                        )
                    ),
                ),
                (
                    "generated_builtins",
                    dumps(("module", "builtins"))
                    if builtins is native_builtins
                    else observe_value(builtins),
                ),
            )
            if facts.generated
            else ()
        )
        context.evidence.append(
            m.Infra.NativeBindingEvidence(
                binding=context.binding,
                kind=kind,
                supplier=facts.supplier,
                name=facts.value[0].__name__,
                qualname=function.__qualname__,
                code=cls._code_evidence(facts.code).model_dump_json(),
                operands=(
                    *facts.generated_operands,
                    *generated_storage,
                    ("module", observe_value(facts.value[0].__module__)),
                    (
                        "annotations",
                        observe_value(function.__annotations__, construction=True),
                    ),
                    (
                        "globals",
                        dumps(
                            tuple(
                                (
                                    name,
                                    observe_value(
                                        item,
                                        construction=facts.generated,
                                    ),
                                )
                                for name, item in sorted(facts.global_bindings.items())
                                if name not in facts.operational_globals
                            )
                        ),
                    ),
                    ("defaults", observe_value(facts.value[0].__defaults__)),
                    (
                        "keyword_defaults",
                        dumps(
                            tuple(
                                (name, observe_value(item))
                                for name, item in sorted(
                                    (facts.value[0].__kwdefaults__ or {}).items()
                                )
                            )
                        ),
                    ),
                    (
                        "closure",
                        dumps(
                            tuple(
                                (name, observe_value(item))
                                for name, item in sorted(facts.nonlocals.items())
                            )
                        ),
                    ),
                    ("wrapped", observe_value(wrapped)),
                ),
                operational=tuple(
                    (
                        f"global.{name}",
                        observe_value(item, construction=facts.generated),
                    )
                    for name, item in facts.global_bindings.items()
                    if name in facts.operational_globals
                ),
            ),
        )

    @classmethod
    def _receiver_namespaces(
        cls,
        receiver: t.Infra.NativeOperand,
        attribute: str | None = None,
    ) -> tuple[Mapping[str, t.Infra.NativeOperand], ...]:
        """Read a LOAD_ATTR receiver's raw storage in native lookup order.

        Returns:
            Class storage along the native MRO, the module storage, or none.

        """
        if cls._is_class(receiver):
            metadata = tuple(
                cls._class_namespace(owner) for owner in cls._native_mro(type(receiver))
            )
            return (
                *(
                    {
                        name: descriptor
                        for name, descriptor in namespace.items()
                        if (attribute is None or name == attribute)
                        and cls._native_data_descriptor(descriptor)
                    }
                    for namespace in metadata
                ),
                *(cls._class_namespace(owner) for owner in cls._native_mro(receiver)),
                *metadata,
            )
        if isinstance(receiver, ModuleType):
            return (
                cls._module_namespace(receiver),
                *(
                    cls._class_namespace(owner)
                    for owner in cls._native_mro(type(receiver))
                ),
            )
        for owner in cls._native_mro(type(receiver)):
            descriptor = cls._class_namespace(owner).get("__dict__")
            if (
                cls._is_descriptor(descriptor)
                and type(descriptor) is GetSetDescriptorType
                and descriptor.__objclass__ is owner
            ):
                read_dictionary: Callable[
                    [t.Infra.NativeOperand], Mapping[str, t.Infra.NativeOperand]
                ] = descriptor.__get__
                return (
                    read_dictionary(receiver),
                    *(
                        cls._class_namespace(base)
                        for base in cls._native_mro(type(receiver))
                    ),
                )
        return tuple(
            cls._class_namespace(base) for base in cls._native_mro(type(receiver))
        )

    @classmethod
    def _native_data_descriptor(cls, value: t.Infra.NativeOperand) -> bool:
        """Read native descriptor priority without invoking its reader.

        Returns:
            Whether this value's native type declares a data descriptor.

        """
        namespaces = tuple(
            cls._class_namespace(owner) for owner in cls._native_mro(type(value))
        )
        return any("__get__" in namespace for namespace in namespaces) and any(
            "__set__" in namespace or "__delete__" in namespace
            for namespace in namespaces
        )

    @classmethod
    def _absent_edge(
        cls,
        context: p.Infra.NativeObservationContext,
        facts: p.Infra.NativeFunctionObservationContext,
        edge: str,
        name: str,
    ) -> p.Result[bool]:
        """Record one absent native attribute edge once, or contradict a known edge.

        Returns:
            Success after recording, or the contradiction of a now-absent edge.

        """
        missing = f"{edge}.{name}"
        if missing in context.edges:
            return r[bool].fail(
                f"native edge became absent: {missing}; "
                f"supplier={facts.supplier}; "
                f"qualname={facts.value[0].__qualname__}",
            )
        if missing not in context.absent_edges:
            context.absent_edges.add(missing)
            context.evidence.append(
                m.Infra.NativeBindingEvidence(
                    binding=missing,
                    kind="absent",
                    supplier=facts.supplier,
                    name=name,
                    qualname=edge,
                )
            )
        return r.ok(value=True)

    @classmethod
    def _callable_operand(cls, value: t.Infra.NativeOperand) -> bool:
        """Elect a non-class edge target that the observation must follow.

        Returns:
            Whether the target is a function, native descriptor or callable storage.

        """
        return (
            any(
                type(value) is kind
                for kind in (
                    FunctionType,
                    MethodType,
                    property,
                    classmethod,
                    staticmethod,
                )
            )
            or cls._native_builtin(value)
            or cls._native_wrapper_kind(value) is not None
            or cls._callable_storage(value)
        )

    @classmethod
    def _function_attribute_edges(
        cls,
        context: p.Infra.NativeObservationContext,
        facts: p.Infra.NativeFunctionObservationContext,
        instructions: t.Infra.NativeInstructionFacts,
        *,
        bound_receiver: t.Infra.NativeOperand | None = None,
    ) -> p.Result[bool]:
        """Follow actual native LOAD_GLOBAL and LOAD_ATTR edges without descriptors.

        Returns:
            The original lexical attribute graph or its first absent-edge contradiction.

        """
        # Query actual native global/attribute edges, not every name in
        # an ambient module's dictionary. No descriptor is executed.
        receiver = None
        edge = context.binding
        rows = cls._instructions(facts.code, instructions)
        for index, instruction in enumerate(rows):
            if instruction.opname in {
                c.Infra.OpCode.LOAD_GLOBAL,
                c.Infra.OpCode.LOAD_FAST,
            }:
                receiver = cls._loaded_root_value(facts, instruction, bound_receiver)
                edge = (
                    f"{context.binding}.global.{instruction.argval}"
                    if instruction.opname == c.Infra.OpCode.LOAD_GLOBAL
                    else f"{context.binding}.receiver"
                )
                if receiver is not None:
                    cls._loaded_native_edge(
                        context,
                        facts,
                        edge,
                        receiver,
                        called=(
                            bool(instruction.arg and instruction.arg & 1)
                            if instruction.opname == c.Infra.OpCode.LOAD_GLOBAL
                            else index + 1 < len(rows)
                            and rows[index + 1].opname == "PUSH_NULL"
                        ),
                    )
            elif (
                instruction.opname == c.Infra.OpCode.LOAD_ATTR and receiver is not None
            ):
                cls._enqueue_lookup_readers(
                    context,
                    receiver,
                    instruction.argval,
                    f"{edge}.{instruction.argval}",
                )
                namespaces = cls._receiver_namespaces(receiver, instruction.argval)
                if not namespaces:
                    receiver = None
                    continue
                found = next(
                    (
                        namespace
                        for namespace in namespaces
                        if instruction.argval in namespace
                    ),
                    None,
                )
                if found is None:
                    absent = cls._absent_edge(context, facts, edge, instruction.argval)
                    if absent.failure:
                        return absent
                    receiver = None
                    continue
                if isinstance(receiver, ModuleType):
                    supplier = found.get("__name__")
                    if cls._is_native(supplier, str):
                        cls._module_generated_owners(context, supplier, found)
                receiver = cls._lexical_stored_value(
                    receiver, found[instruction.argval]
                )
                edge += f".{instruction.argval}"
                cls._loaded_native_edge(
                    context,
                    facts,
                    edge,
                    receiver,
                    called=instruction.arg is not None and bool(instruction.arg & 1),
                )
            else:
                receiver = None
        return r.ok(value=True)

    @staticmethod
    def _loaded_root_value(
        facts: p.Infra.NativeFunctionObservationContext,
        instruction: Instruction,
        bound_receiver: t.Infra.NativeOperand | None,
    ) -> t.Infra.NativeOperand | None:
        """Resolve only a loaded global or the actual bound receiver.

        Returns:
            The native operand available at this load site.

        """
        if instruction.opname == c.Infra.OpCode.LOAD_GLOBAL:
            return facts.global_bindings.get(instruction.argval)
        if facts.code.co_argcount and instruction.argval == facts.code.co_varnames[0]:
            return bound_receiver
        return None

    @classmethod
    def _enqueue_lookup_readers(
        cls,
        context: p.Infra.NativeObservationContext,
        receiver: t.Infra.NativeOperand,
        name: str,
        edge: str,
    ) -> None:
        """Retain native lookup priors without invoking authored accessors."""
        namespaces = tuple(
            cls._class_namespace(owner) for owner in cls._native_mro(type(receiver))
        )
        reader = next(
            (
                namespace["__getattribute__"]
                for namespace in namespaces
                if "__getattribute__" in namespace
            ),
            None,
        )
        if reader is not None:
            context.pending.append((
                f"{edge}.reader",
                MethodType(reader, receiver)
                if type(reader) is FunctionType
                else reader,
                context.supplier,
                context.owner_source,
                "execution",
            ))
        stored = next(
            (
                namespace[name]
                for namespace in cls._receiver_namespaces(receiver, name)
                if name in namespace
            ),
            None,
        )
        if (
            cls._is_native(stored, property)
            and stored.fget is not None
            and (
                not cls._is_class(receiver)
                or any(namespace.get(name) is stored for namespace in namespaces)
            )
        ):
            context.pending.append((
                f"{edge}.getter",
                MethodType(stored.fget, receiver),
                context.supplier,
                context.owner_source,
                "execution",
            ))
        elif stored is None and not any(
            name in namespace for namespace in cls._receiver_namespaces(receiver, name)
        ):
            missing_reader = (
                cls._module_namespace(receiver).get("__getattr__")
                if isinstance(receiver, ModuleType)
                else next(
                    (
                        namespace["__getattr__"]
                        for namespace in namespaces
                        if "__getattr__" in namespace
                    ),
                    None,
                )
            )
            if missing_reader is not None:
                context.pending.append((
                    f"{edge}.missing_reader",
                    missing_reader,
                    context.supplier,
                    context.owner_source,
                    "execution",
                ))

    @classmethod
    def _loaded_native_edge(
        cls,
        context: p.Infra.NativeObservationContext,
        facts: p.Infra.NativeFunctionObservationContext,
        edge: str,
        value: t.Infra.NativeOperand,
        *,
        called: bool,
    ) -> None:
        """Record one consumed attribute and distinguish a call from type metadata.

        Raises:
            ValueError: If the same consumed attribute changes during observation.

        """
        if cls._is_class(value) or cls._callable_operand(value):
            context.pending.append((
                edge,
                value,
                facts.supplier,
                str(cls._source_path(facts.origin, context.paths)),
                "execution" if called else "storage_type",
            ))
        else:
            observed = m.Infra.NativeBindingEvidence(
                binding=f"{edge}.value",
                kind="attribute_read",
                supplier=facts.supplier,
                name=edge.rpartition(".")[2],
                qualname=facts.value[0].__qualname__,
                operands=(
                    (
                        "value",
                        cls._value(
                            value, context=context, binding=edge, construction=False
                        ),
                    ),
                ),
            )
            previous = cls._binding_evidence(context, observed.binding)
            if previous is None:
                context.evidence.append(observed)
            elif previous != observed:
                msg = f"native attribute changed while being observed: {edge}"
                raise ValueError(msg)

    @classmethod
    def _capture_function(
        cls,
        context: p.Infra.NativeObservationContext,
        value: FunctionType,
        kind: str,
        instructions: t.Infra.NativeInstructionFacts,
    ) -> p.Result[bool]:
        """Observe one actual function in original source, graph and evidence order.

        Returns:
            Complete native function evidence or its first authentication failure.

        """
        captured = cls._capture_function_source(context, value)
        if captured.failure:
            return r[bool].from_failure(captured)
        facts = captured.value
        if context.lexical and context.role == "storage_type":
            context.evidence.append(
                m.Infra.NativeBindingEvidence(
                    binding=context.binding,
                    kind="function_metadata",
                    supplier=facts.supplier,
                    name=value.__name__,
                    qualname=value.__qualname__,
                    code=cls._code_evidence(facts.code).model_dump_json(),
                )
            )
            return r.ok(value=True)
        facts = cls._function_namespaces(context, facts, instructions)
        if context.lexical:
            attributes = cls._function_attribute_edges(context, facts, instructions)
            if attributes.failure:
                return attributes
            cls._function_descriptor_edges(context, facts)
        cls._enqueue_function_operands(context, facts)
        cls._capture_function_evidence(context, facts, kind)
        return r.ok(value=True)

    @classmethod
    def _capture_executable(
        cls,
        context: p.Infra.NativeObservationContext,
        value: t.Infra.NativeOperand,
        instructions: t.Infra.NativeInstructionFacts,
    ) -> p.Result[bool]:
        """Dispatch the remaining executable categories in their original order.

        Returns:
            The admitted executable observation or its first native failure.

        """
        kind = cls._type_attr("__name__", type(value), type(type(value)))
        if any(owner is GenericAlias for owner in cls._native_mro(type(value))):
            return cls._capture_generic_alias(context, value)
        wrapper_kind = cls._native_wrapper_kind(value)
        if wrapper_kind is not None:
            return cls._capture_wrapper(context, value, kind, wrapper_kind)
        if not cls._is_native(value, FunctionType):
            return cls._capture_native_callable(context, value, kind)
        return cls._capture_function(context, value, kind, instructions)

    @classmethod
    def _capture_binding(
        cls,
        context: p.Infra.NativeObservationContext,
        value: t.Infra.NativeOperand,
        instructions: t.Infra.NativeInstructionFacts,
    ) -> p.Result[bool]:
        """Dispatch each first-visited native identity without changing its queue.

        Returns:
            The original category result before advancing to another identity.

        """
        if cls._is_function_binding(value):
            return cls._capture_function_binding(context, value)
        if cls._is_class(value):
            return cls._capture_class(context, value, context.binding, instructions)
        if cls._is_native(value, MethodType):
            return cls._capture_bound_method(context, value, instructions)
        if cls._is_native(value, property):
            return cls._capture_property(context, value)
        if cls._is_descriptor(value) and any(
            cls._is_native(value, kind)
            for kind in (
                ClassMethodDescriptorType,
                MethodDescriptorType,
                WrapperDescriptorType,
            )
        ):
            return cls._capture_descriptor(context, value)
        return cls._capture_executable(context, value, instructions)

    @classmethod
    def _capture_native_suppliers(
        cls, context: p.Infra.NativeObservationContext
    ) -> p.Result[bool]:
        """Elect original interpreter suppliers before accepting any nomination.

        Returns:
            Every original supplier source, or its first physical election failure.

        """
        for supplier in (
            "builtins",
            "_operator",
            "_functools",
            "_typing",
            "operator",
            "functools",
            "typing",
            "types",
            "gc",
        ):
            elected = FlextInfraWorkspaceEnvironmentProvenance.module_source(supplier)
            if elected.failure:
                return r[bool].from_failure(elected)
            context.sources.add((
                supplier,
                str(cls._source_path(elected.value, context.paths)),
                "",
            ))
        return r.ok(value=True)

    @classmethod
    def _capture_nominations(
        cls, names: Sequence[str | p.Infra.SourceClassReference]
    ) -> p.Result[tuple[p.Infra.SourceClassReference, ...]]:
        """Validate exactly one complete-module or lexical selection contract.

        Returns:
            Original ordered nominations, or the original contract refusal.

        """
        nominations = tuple(
            m.Infra.SourceClassReference(target=item)
            if cls._is_native(item, str)
            else m.Infra.SourceClassReference.model_validate(item)
            for item in names
        )
        if not nominations or any(
            not item.target
            or not all(part.isidentifier() for part in item.target.split("."))
            or any(not part.isidentifier() for part in item.attributes)
            or item.qualified_base
            for item in nominations
        ):
            return r[tuple[p.Infra.SourceClassReference, ...]].fail(
                "invalid native source selection"
            )
        selected = all(item.attributes for item in nominations)
        if any(item.attributes for item in nominations) and not selected:
            return r[tuple[p.Infra.SourceClassReference, ...]].fail(
                "mixed native selection contracts"
            )
        return r.ok(nominations)

    @classmethod
    def _capture_next(
        cls,
        context: p.Infra.NativeObservationContext,
        instructions: t.Infra.NativeInstructionFacts,
    ) -> p.Result[bool]:
        """Admit exactly the next native identity after draining registered edges.

        Returns:
            The original alias/body observation or its first graph contradiction.

        """
        for registered, owner in context.references:
            supplier, _, _qualified = cls._symbol(owner).partition("::")
            context.pending.append((
                f"{registered}.native_type",
                owner,
                supplier,
                "",
                "storage_type",
            ))
        context.references.clear()
        incoming, value, supplier, owner_source, role = context.pending.pop()
        if cls._is_native(value, MethodType):
            value = cls._canonical_bound_method(context, value)
        captured = context.visited.get(id(value))
        binding = f"@{len(context.visited)}" if captured is None else captured[1]
        previous = context.edges.get(incoming)
        if incoming in context.absent_edges or (
            previous is not None and previous != binding
        ):
            return r[bool].fail(
                f"native edge changed target: {incoming}; supplier={supplier}",
            )
        if previous is None:
            context.edges[incoming] = binding
            context.evidence.append(
                m.Infra.NativeBindingEvidence(
                    binding=incoming,
                    kind="alias",
                    supplier=supplier,
                    name="",
                    qualname="",
                    operands=(("target", binding),),
                )
            )
        context.binding_context = f"{incoming}; body={binding}; supplier={supplier}"
        context.incoming = incoming
        context.binding = binding
        context.supplier = supplier
        context.owner_source = owner_source
        context.role = role
        if captured is not None:
            promoted = cls._promote_native_binding(context, value, instructions)
            return (
                promoted.map_error(
                    lambda error: f"{error}; binding={incoming}; supplier={supplier}"
                )
                if promoted.failure
                else promoted
            )
        context.visited[id(value)] = (value, binding)
        observed_binding = cls._capture_binding(context, value, instructions)
        if observed_binding.failure:

            def binding_error(error: str) -> str:
                return f"{error}; binding={incoming}; supplier={supplier}"

            return r[bool].from_failure(observed_binding).map_error(binding_error)
        return r.ok(value=True)

    @classmethod
    def _canonical_bound_method(
        cls,
        context: p.Infra.NativeObservationContext,
        value: MethodType,
    ) -> MethodType:
        """Reuse a retained interpreter binding across repeated descriptor reads.

        Returns:
            The same native function/receiver pair already in this observation.

        """
        return next(
            (
                previous
                for previous, _binding in context.visited.values()
                if cls._is_native(previous, MethodType)
                and previous.__func__ is value.__func__
                and previous.__self__ is value.__self__
            ),
            value,
        )

    @staticmethod
    def _binding_evidence(
        context: p.Infra.NativeObservationContext,
        binding: str,
    ) -> p.Infra.NativeBindingEvidence | None:
        """Index appended observations without copying or reordering their owners.

        Returns:
            The first original observation of the requested binding, if present.

        """
        for index in range(len(context.evidence_index), len(context.evidence)):
            observed = context.evidence[index]
            context.evidence_index.setdefault(observed.binding, observed)
        return context.evidence_index.get(binding)

    @classmethod
    def _promote_native_binding(
        cls,
        context: p.Infra.NativeObservationContext,
        value: t.Infra.NativeOperand,
        instructions: t.Infra.NativeInstructionFacts,
    ) -> p.Result[bool]:
        """Expand metadata only when an observed invocation reaches that identity.

        Returns:
            The unchanged metadata or the complete executable observation.

        Raises:
            StopIteration: If a visited binding has no original observation.
            ValueError: If an indexed observation is absent from its ordered owner.

        """
        if context.role != "execution":
            return r.ok(value=True)
        observed = cls._binding_evidence(context, context.binding)
        if observed is None:
            raise StopIteration
        if observed.kind in {
            "class_metadata",
            "function_metadata",
            "bound_method_metadata",
        }:
            for index, item in enumerate(context.evidence):
                if item is observed:
                    del context.evidence[index]
                    break
            else:
                msg = "list.remove(x): x not in list"
                raise ValueError(msg)
            del context.evidence_index[observed.binding]
            return cls._capture_binding(context, value, instructions)
        if cls._is_class(value) and id(value) not in context.expanded_classes:
            cls._enqueue_class_members(
                context,
                value,
                context.binding,
                (
                    observed.supplier,
                    str(
                        cls._source_path(
                            context.origins[observed.supplier], context.paths
                        )
                    ),
                    observed.qualname,
                    cls._class_namespace(value),
                ),
            )
        return r.ok(value=True)

    @classmethod
    def _capture(
        cls,
        names: Sequence[str | p.Infra.SourceClassReference],
        *,
        paths: Sequence[tuple[Path, Path]],
    ) -> p.Result[p.Infra.NativeImportObservation]:
        """Observe nominated modules or lexical entrypoints without running factories.

        Plain module names request complete inventories through the existing
        public API. Typed lexical paths select an invocation's executable graph.

        Returns:
            Native binding evidence and sources, or the first admission failure.

        """
        context = m.Infra.NativeObservationContext(paths=tuple(paths))
        suppliers = cls._capture_native_suppliers(context)
        if suppliers.failure:
            return r[p.Infra.NativeImportObservation].from_failure(suppliers)
        scope = ContextVar[t.Infra.NativeInvocationFacts | None].get(
            cls._compilation_facts
        )
        instructions: t.Infra.NativeInstructionFacts = (
            scope[1] if scope is not None else {}
        )
        selected = cls._capture_nominations(names)
        if selected.failure:
            return r[p.Infra.NativeImportObservation].from_failure(selected)
        nominations = selected.value
        context.lexical = all(item.attributes for item in nominations)
        for nomination in nominations:
            nominated = cls._nominate_module(context, nomination, instructions)
            if nominated.failure:
                return r[p.Infra.NativeImportObservation].from_failure(nominated)
        while context.pending or context.references:
            observed = cls._capture_next(context, instructions)
            if observed.failure:
                return r[p.Infra.NativeImportObservation].from_failure(observed)
        return r.ok(
            m.Infra.NativeImportObservation.model_validate({
                "runtime": (Path(sys.executable).resolve()),
                "runtime_prefix": (Path(sys.prefix).absolute()),
                "modules": (nominations),
                "sources": (tuple(sorted(context.sources))),
                "bindings": (
                    tuple(sorted(context.evidence, key=lambda item: item.binding))
                ),
            })
        )

    @staticmethod
    def _binding_index(
        snapshot: p.Infra.NativeImportObservation,
    ) -> p.Result[dict[str, p.Infra.NativeBindingEvidence]]:
        """Index bindings and validate aliases after rejecting duplicates.

        Returns:
            The complete binding index, or its first validation failure.

        """
        result_type = r[dict[str, p.Infra.NativeBindingEvidence]]
        indexed: dict[str, p.Infra.NativeBindingEvidence] = {}
        for item in snapshot.bindings:
            if item.binding in indexed:
                return result_type.fail(
                    f"duplicate native binding: {item.binding}; "
                    f"supplier={item.supplier}; qualname={item.qualname}",
                )
            indexed[item.binding] = item
        for item in snapshot.bindings:
            if item.kind != "alias":
                continue
            if len(item.operands) != 1 or item.operands[0][0] != "target":
                return result_type.fail(
                    f"native alias lacks one target: {item.binding}; "
                    f"supplier={item.supplier}; qualname={item.qualname}",
                )
            target = indexed.get(item.operands[0][1])
            if (
                target is None
                or target.kind == "alias"
                or not target.binding.startswith("@")
                or not target.binding[1:].isdecimal()
            ):
                return result_type.fail(
                    f"native alias target is not a native body: "
                    f"{item.binding} -> {item.operands[0][1]}; "
                    f"supplier={item.supplier}; qualname={item.qualname}",
                )
        return result_type.ok(indexed)

    @staticmethod
    def _compare_epoch(
        observed: p.Infra.NativeImportObservation,
        reference: p.Infra.NativeImportObservation,
    ) -> p.Result[bool]:
        """Compare runtime, nominations and source elections before graph bodies.

        Returns:
            The first epoch mismatch or the same native import epoch.

        """
        if (
            observed.runtime != reference.runtime
            or observed.runtime_prefix != reference.runtime_prefix
        ):
            return r[bool].fail(
                f"native reference runtime differs: {observed.runtime} "
                f"!= {reference.runtime}; prefix={observed.runtime_prefix} "
                f"!= {reference.runtime_prefix}"
            )
        if observed.modules != reference.modules:
            return r[bool].fail("native reference elected module epoch differs")
        if observed.sources != reference.sources:
            extra = sorted(set(observed.sources).difference(reference.sources))
            missing = sorted(set(reference.sources).difference(observed.sources))
            witnesses = tuple(
                (
                    label,
                    source,
                    tuple(
                        (item.binding, item.kind, item.supplier, item.qualname)
                        for item in snapshot.bindings
                        if f"{item.supplier}::{item.qualname}" == source[0]
                    ),
                )
                for label, snapshot, sources in (
                    ("observed", observed, extra),
                    ("reference", reference, missing),
                )
                for source in sources
            )
            return r[bool].fail(
                "native reference source epoch differs: "
                f"extra={extra} missing={missing}; witnesses={witnesses}"
            )
        return r.ok(value=True)

    @staticmethod
    def _compare_inventory(
        actual: Mapping[str, p.Infra.NativeBindingEvidence],
        expected: Mapping[str, p.Infra.NativeBindingEvidence],
    ) -> p.Result[bool]:
        """Compare the exact elected native binding inventory.

        Returns:
            The first inventory mismatch with its original identity context.

        """
        if expected.keys() != actual.keys():
            only_native = actual.keys() - expected.keys()
            only_imported = expected.keys() - actual.keys()
            identities: list[str] = []
            identity_fields = {"binding", "kind", "supplier", "name", "qualname"}
            for side, current, opposite, differing in (
                ("native", actual, expected, only_native),
                ("imported", expected, actual, only_imported),
            ):
                for binding in sorted(differing, key=lambda name: (len(name), name))[
                    :3
                ]:
                    item = current[binding]
                    parent = binding.rpartition(".")[0]
                    target = dict(item.operands).get("target", "")
                    context = tuple(
                        (
                            role,
                            cast(
                                "m.Infra.NativeBindingEvidence", candidate
                            ).model_dump_json(include=identity_fields)
                            if candidate is not None
                            else None,
                        )
                        for role, candidate in (
                            ("binding", item),
                            ("target_body", current.get(target)),
                            ("parent_body", current.get(parent)),
                            ("opposite_parent_body", opposite.get(parent)),
                        )
                    )
                    identities.append(f"side={side}; context={context}")
            return r[bool].fail(
                "producer executable binding inventory differs: "
                f"only_native_count={len(only_native)} "
                f"first={sorted(only_native, key=len)[:3]}; "
                f"only_imported_count={len(only_imported)} "
                f"first={sorted(only_imported, key=len)[:3]}; "
                f"identities={tuple(identities)}"
            )
        return r.ok(value=True)

    @staticmethod
    def _compare_binding_metadata(
        item: p.Infra.NativeBindingEvidence,
        native: p.Infra.NativeBindingEvidence,
    ) -> p.Result[bool]:
        """Compare every executable binding field before its code witness.

        Returns:
            The first binding mismatch or exactly matching native metadata.

        """
        live = item.model_dump(exclude={"code", "operational"})
        cold = native.model_dump(exclude={"code", "operational"})
        if live != cold:
            operands = dict(item.operands)
            imported = dict(native.operands)
            return r[bool].fail(
                f"producer native binding differs: {item.binding}; "
                f"supplier={item.supplier}; qualname={item.qualname}; "
                f"fields={
                    tuple(
                        key
                        for key in live
                        if key != 'operands' and live[key] != cold[key]
                    )
                }; "
                f"operands={
                    tuple(
                        sorted(
                            key
                            for key in operands.keys() | imported.keys()
                            if operands.get(key) != imported.get(key)
                        )
                    )
                }; "
                f"observed_kind={item.kind}; reference_kind={native.kind}; "
                f"observed_target={operands.get('target')}; "
                f"reference_target={imported.get('target')}"
            )
        return r.ok(value=True)

    @staticmethod
    def _compare_binding_code(
        observed: p.Infra.NativeImportObservation,
        reference: p.Infra.NativeImportObservation,
        item: p.Infra.NativeBindingEvidence,
        native: p.Infra.NativeBindingEvidence,
    ) -> p.Result[bool]:
        """Compare complete native code witnesses and retain first-delta evidence.

        Returns:
            The first complete compiler mismatch or identical native code.

        """
        if item.code is None or native.code is None:
            if item.code != native.code:
                return r[bool].fail(
                    "producer native code presence differs: "
                    f"{item.binding}; "
                    f"supplier={item.supplier}; qualname={item.qualname}",
                )
            return r.ok(value=True)
        actual_code = m.Infra.NativeCodeEvidence.model_validate_json(item.code)
        expected_code = m.Infra.NativeCodeEvidence.model_validate_json(native.code)
        if not FlextInfraWorkspaceNativeReference._code_matches(
            actual_code, expected_code
        ):
            live = actual_code.model_dump()
            cold = expected_code.model_dump()
            field = next((key for key in live if live[key] != cold[key]), None)
            witnesses = (actual_code.witness or b"", expected_code.witness or b"")
            offset = next(
                (
                    i
                    for i, (a, b) in enumerate(itertools.zip_longest(*witnesses))
                    if a != b
                ),
                None,
            )
            return r[bool].fail(
                "producer executed code differs from native import: "
                f"{item.binding}; "
                f"supplier={item.supplier}; qualname={item.qualname}; "
                f"first_code_field={field}; "
                f"witness_bytes={tuple(map(len, witnesses))}; "
                f"first_witness_byte={offset}; "
                f"witness_windows={
                    tuple(
                        witness[max((offset or 0) - 24, 0) : (offset or 0) + 24]
                        for witness in witnesses
                    )
                }; "
                f"observed_filename={actual_code.filename!r}; "
                f"reference_filename={expected_code.filename!r}; "
                f"observed_name={actual_code.name!r}; "
                f"reference_name={expected_code.name!r}; "
                f"observed_firstlineno={actual_code.firstlineno}; "
                f"reference_firstlineno={expected_code.firstlineno}; "
                f"observed_aliases={
                    tuple(
                        alias.binding
                        for alias in observed.bindings
                        if alias.kind == 'alias'
                        and alias.operands == (('target', item.binding),)
                    )
                }; "
                f"reference_aliases={
                    tuple(
                        alias.binding
                        for alias in reference.bindings
                        if alias.kind == 'alias'
                        and alias.operands == (('target', native.binding),)
                    )
                }",
            )
        return r.ok(value=True)

    @staticmethod
    def compare(
        observed: p.Infra.NativeImportObservation,
        reference: p.Infra.NativeImportObservation,
    ) -> p.Result[bool]:
        """Compare complete native compiler witnesses without code deserialization.

        Returns:
            The first epoch, binding or compiler mismatch in the original order.

        """
        epoch = FlextInfraWorkspaceNativeReference._compare_epoch(observed, reference)
        if epoch.failure:
            return epoch
        indexes: list[dict[str, p.Infra.NativeBindingEvidence]] = []
        for snapshot in (observed, reference):
            indexed = FlextInfraWorkspaceNativeReference._binding_index(snapshot)
            if indexed.failure:
                return r[bool].from_failure(indexed)
            indexes.append(indexed.value)
        actual, expected = indexes
        inventory = FlextInfraWorkspaceNativeReference._compare_inventory(
            actual, expected
        )
        if inventory.failure:
            return inventory
        for item in observed.bindings:
            native = expected[item.binding]
            metadata = FlextInfraWorkspaceNativeReference._compare_binding_metadata(
                item, native
            )
            if metadata.failure:
                return metadata
            code = FlextInfraWorkspaceNativeReference._compare_binding_code(
                observed, reference, item, native
            )
            if code.failure:
                return code
        return r.ok(value=True)

    @classmethod
    def authored_sources_current(
        cls,
        observed: p.Infra.NativeImportObservation,
        inputs: Sequence[p.Cli.AtomicFileReceipt],
    ) -> p.Result[bool]:
        """Check authored code against pinned bytes without authenticating emissions.

        Generated code remains pending until the source-backed native import and
        complete observation comparison. This check grants no reference or write.

        Returns:
            The authored-code check or its first physical/compiler failure.

        """
        return cls._authored_sources_current(observed, inputs)

    @classmethod
    def _authored_code_units(
        cls,
        binding: p.Infra.NativeBindingEvidence,
        executed: p.Infra.NativeCodeEvidence,
        states: Mapping[Path, p.Cli.AtomicFileReceipt],
        module_spec: ModuleSpec,
        *,
        frozen_loader: InspectLoader,
    ) -> p.Result[tuple[t.Infra.NativeCode, ...]]:
        """Compile the elected source only after its physical receipt is proved.

        The caller supplies the native frozen importer through InspectLoader.
        Filesystem producers remain bound to their captured physical receipts.

        Returns:
            The native root and nested units or the first physical source failure.

        """
        result_type = r[tuple[t.Infra.NativeCode, ...]]
        if module_spec.origin == "frozen":
            root = frozen_loader.get_code(module_spec.name)
            if root is None:
                return result_type.fail(
                    f"frozen native supplier has no code: {module_spec.name}"
                )
        else:
            receipt = states.get(Path(executed.filename))
            if receipt is None:
                return result_type.fail(
                    f"authored producer source is not pinned: {binding.binding}",
                )
            read = u.Cli.atomic_read_binary_file_state(receipt.path, required=True)
            if read.failure:
                return result_type.from_failure(read)
            state = read.value
            verified = u.Cli.atomic_read_binary_file_receipt(
                receipt.path, required=True
            )
            if verified.failure:
                return result_type.from_failure(verified)
            if verified.value != receipt or state.content is None:
                return result_type.fail(f"authored source changed: {receipt.path}")
            root = compile(
                state.content,
                executed.filename,
                "exec",
                dont_inherit=True,
                optimize=sys.flags.optimize,
            )
        return result_type.ok(cls._code_units(root))

    @classmethod
    def _candidate_code_differences(
        cls,
        executed: p.Infra.NativeCodeEvidence,
        name: str,
        codes: Sequence[t.Infra.NativeCode],
    ) -> t.StrTuple:
        """Describe every same-named compiler candidate without admitting one.

        Returns:
            Original candidate locations, differing fields, and witness digests.

        """
        differences: list[str] = []
        executed_fields = executed.model_dump()
        for code in codes:
            if code.co_name != name:
                continue
            candidate = cls._code_evidence(code)
            candidate_fields = candidate.model_dump()
            differences.append(
                f"qualname={code.co_qualname!r},"
                f"firstlineno={code.co_firstlineno},"
                f"differing_fields={
                    tuple(
                        field
                        for field in m.Infra.NativeCodeEvidence.model_fields
                        if executed_fields[field] != candidate_fields[field]
                    )
                },"
                f"witness_sha256={
                    u.Cli.sha256_bytes(candidate.witness)
                    if candidate.witness is not None
                    else None
                }"
            )
        return tuple(differences)

    @classmethod
    def _authored_sources_current(
        cls,
        observed: p.Infra.NativeImportObservation,
        inputs: Sequence[p.Cli.AtomicFileReceipt],
    ) -> p.Result[bool]:
        """Authenticate authored driver code before read-only reference staging.

        Generated units remain pending independent native-import authentication;
        neither this authored subset nor its result grants publication authority.

        Returns:
            Successful source authentication or the first provenance failure.

        """
        states = {item.path: item for item in inputs}
        compiled: dict[str, tuple[t.Infra.NativeCode, ...]] = {}
        admitted = 0
        for binding in observed.bindings:
            if binding.code is None:
                continue
            executed = m.Infra.NativeCodeEvidence.model_validate_json(binding.code)
            module = sys.modules[binding.supplier]
            module_spec = FlextInfraWorkspaceNativeReference._module_namespace(module)[
                "__spec__"
            ]
            if not FlextInfraWorkspaceNativeReference._is_native(
                module_spec, ModuleSpec
            ):
                return r[bool].fail(
                    f"authored native supplier has no module spec: {binding.supplier}"
                )
            frozen = module_spec.origin == "frozen"
            if executed.filename.startswith("<") and not frozen:
                # A generated unit has no authored module code unit. Only the
                # independent native import can establish its expected emission.
                admitted += 1
                continue
            key = binding.supplier if frozen else executed.filename
            if key not in compiled:
                units = cls._authored_code_units(
                    binding,
                    executed,
                    states,
                    module_spec,
                    frozen_loader=FrozenImporter(),
                )
                if units.failure:
                    return r[bool].from_failure(units)
                compiled[key] = units.value
            if executed.witness is None or not any(
                code.co_name == executed.name
                and code.co_firstlineno == executed.firstlineno
                and FlextInfraWorkspaceNativeReference._code_matches(
                    executed,
                    FlextInfraWorkspaceNativeReference._code_evidence(code),
                )
                for code in compiled[key]
            ):
                differences = cls._candidate_code_differences(
                    executed, executed.name, compiled[key]
                )
                receipt = states.get(Path(executed.filename))
                return r[bool].fail(
                    f"authored producer code differs from pinned native source: "
                    f"{binding.binding}; supplier={binding.supplier}; "
                    f"qualname={binding.qualname}; filename={executed.filename!r}; "
                    f"name={executed.name!r}; firstlineno={executed.firstlineno}; "
                    f"source_candidates={
                        tuple(
                            (code.co_qualname, code.co_firstlineno)
                            for code in compiled[key]
                            if code.co_name == executed.name
                        )
                    }; observed_witness_sha256={
                        u.Cli.sha256_bytes(executed.witness)
                        if executed.witness is not None
                        else None
                    }; pinned_source_sha256={
                        receipt.sha256 if receipt is not None else None
                    }; compiler_python={tuple(sys.version_info[:3])}; "
                    f"compiler_optimize={sys.flags.optimize}; "
                    f"compiler_dont_inherit=True; "
                    f"marshal_version={c.Infra.NATIVE_CODE_WITNESS_MARSHAL_VERSION}; "
                    f"candidate_differences={tuple(differences)}",
                )
            admitted += 1
        if not admitted:
            return r[bool].fail("cold producer authority has no authored driver code")
        return r.ok(value=True)


__all__: list[str] = ["FlextInfraWorkspaceNativeReference"]
