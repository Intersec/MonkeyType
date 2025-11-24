# Copyright (c) 2017-present, Facebook, Inc.
# All rights reserved.
#
# This source code is licensed under the BSD-style license found in the
# LICENSE file in the root directory of this source tree.
import asyncio
import inspect
import os
from types import FrameType
from typing import (
    Any,
    Callable,
    Dict,
    List,
    Optional,
)

from monkeytype.compat import cached_property
from monkeytype.tracing import (
    CallTrace,
    FunctionDefinition,
    FunctionKind,
)
from monkeytype.stubs import (
    ExistingAnnotationStrategy,
    FunctionDefinitionTraced,
    extend_func_traced_types,
)
from monkeytype.util import get_name_in_module


class Dummy:
    @staticmethod
    def a_static_method(foo: Any) -> Optional[FrameType]:
        return inspect.currentframe()

    @classmethod
    def a_class_method(cls, foo: Any) -> Optional[FrameType]:
        return inspect.currentframe()

    def an_instance_method(self, foo: Any, bar: Any) -> Optional[FrameType]:
        return inspect.currentframe()

    def has_complex_signature(
        self,
        a: Any,
        b: Any,
        /,
        c: Any,
        d: Any = 0,
        *e: Any,
        f: Any,
        g: Any = 0,
        **h: Any,
    ) -> Optional[FrameType]:
        return inspect.currentframe()

    @property
    def a_property(self) -> Optional[FrameType]:
        return inspect.currentframe()

    @property
    def a_settable_property(self) -> Optional[FrameType]:
        return inspect.currentframe()

    @a_settable_property.setter
    def a_settable_property(self, unused) -> Optional[FrameType]:
        return inspect.currentframe()

    if cached_property:
        @cached_property
        def a_cached_property(self) -> Optional[FrameType]:
            return inspect.currentframe()


class Outer:
    class Inner:
        def f(self) -> None:
            pass


def transform_path(path: str) -> str:
    """Transform tests/test_foo.py to monkeytype.foo"""
    path = 'monkeytype/' + path[len('tests/'):]
    *basepath, file_name = path.split('/')
    basename, _ext = os.path.splitext(file_name[len('test_'):])
    return '.'.join(basepath + [basename])


def smartcov_paths_hook(paths: List[str]) -> List[str]:
    """Given list of test files to run, return modules to measure coverage of."""
    if not paths:
        return ['monkeytype']
    return [
        transform_path(path)
        for path
        in paths
    ]


def function_kind_from_callable(func: Callable[..., Any]) -> FunctionKind:
    func_or_desc = get_name_in_module(
        func.__module__, func.__qualname__, inspect.getattr_static
    )
    if isinstance(func_or_desc, classmethod):
        return FunctionKind.CLASS
    elif isinstance(func_or_desc, staticmethod):
        return FunctionKind.STATIC
    elif isinstance(func_or_desc, property):
        return FunctionKind.PROPERTY
    elif cached_property and isinstance(func_or_desc, cached_property):
        return FunctionKind.DJANGO_CACHED_PROPERTY

    qualname_parts = func.__qualname__.split('.')
    if len(qualname_parts) <= 1 or qualname_parts[-2] == '<locals>':
        # Top or nested level function
        return FunctionKind.MODULE

    return FunctionKind.INSTANCE


def function_definition_from_callable(
    filepath: str,
    func: Callable[..., Any],
) -> FunctionDefinition:
    module = func.__module__
    qualname = func.__qualname__
    kind = function_kind_from_callable(func)
    signature = inspect.Signature.from_callable(func)
    is_async = asyncio.iscoroutinefunction(func)
    return FunctionDefinition(
        filepath, module, qualname, kind, signature, is_async,
    )

def function_definition_traced_from_callable(
    filepath: str,
    func: Callable[..., Any],
) -> FunctionDefinitionTraced:
    function = function_definition_from_callable(filepath, func)
    return FunctionDefinitionTraced(**function.__dict__)


def function_definition_from_callable_and_traced_types(
    filepath: str,
    func: Callable[..., Any],
    arg_types: Dict[str, type],
    return_type: Optional[type],
    yield_type: Optional[type],
    existing_annotation_strategy: ExistingAnnotationStrategy = ExistingAnnotationStrategy.REPLICATE,
) -> FunctionDefinitionTraced:
    function = function_definition_from_callable(filepath, func)
    return extend_func_traced_types(function, arg_types, return_type,
                                    yield_type, existing_annotation_strategy)


def calltrace_from_callable(
    filepath: str,
    func: Callable[..., Any],
    arg_types: Dict[str, type],
    return_type: Optional[type] = None,
    yield_type: Optional[type] = None,
) -> CallTrace:
    function = function_definition_from_callable(filepath, func)
    return CallTrace(function, arg_types, return_type, yield_type)

