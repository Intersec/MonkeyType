# Copyright (c) 2017-present, Facebook, Inc.
# All rights reserved.
#
# This source code is licensed under the BSD-style license found in the
# LICENSE file in the root directory of this source tree.
import importlib
import importlib.util
import inspect
import re
import sys
import types
from pathlib import Path
from typing import Any, Callable, Optional, Tuple

from monkeytype.compat import cached_property
from monkeytype.exceptions import InvalidTypeError, NameLookupError


def import_module_from_filepath(filepath: str) -> Tuple[types.ModuleType, str]:
    """Get the module from a file path.

    Use the file name stem as the module name.
    Reuse the module if is already loaded in `sys.modules`.
    """
    filepath_obj = Path(filepath)
    module_name = str(filepath_obj.stem)

    module = sys.modules.get(module_name)
    if module is not None:
        # The module is already loaded, reuse it.
        return module, module_name

    dir_path = str(filepath_obj.parent)

    sys.path.insert(0, dir_path)

    try:
        spec = importlib.util.spec_from_file_location(module_name, filepath)
        if spec is None:
            raise NameLookupError(f"Could not import module from {filepath}")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)  # type: ignore[union-attr]
        sys.modules[module_name] = module
    finally:
        sys.path.pop(0)

    return module, module_name


def get_func_in_module(module: str, qualname: str) -> Callable[..., Any]:
    """Return the function specified by qualname in the filepath.

    Raises:
        NameLookupError if we can't find the named function
        InvalidTypeError if we the name isn't a function
    """
    func = get_name_in_module(module, qualname)
    func = inspect.unwrap(func)
    if isinstance(func, types.MethodType):
        func = func.__func__
    elif isinstance(func, property):
        if func.fget is not None:
            if (func.fset is None) and (func.fdel is None):
                func = func.fget
            else:
                raise InvalidTypeError(
                    f"Property {module}.{qualname} has setter or deleter."
                )
        else:
            raise InvalidTypeError(f"Property {module}.{qualname} is missing getter")
    elif cached_property and isinstance(func, cached_property):
        func = func.func
    elif not isinstance(func, (types.FunctionType, types.BuiltinFunctionType)):
        raise InvalidTypeError(
            f"{module}.{qualname} is of type '{type(func)}', not function."
        )
    return func  # type: ignore[no-any-return]


def get_name_in_module(
    module: Optional[str],
    qualname: str,
    attr_getter: Optional[Callable[[Any, str], Any]] = None,
    filepath: Optional[str] = None,
) -> Any:
    """Return the python object specified by qualname in module.

    Raises:
        NameLookupError if the module/qualname cannot be retrieved.
    """
    if '<locals>' in qualname:
        # The type is unavailable as it is local, use Any instead.
        return Any
    if attr_getter is None:
        attr_getter = getattr

    if module is None or module == '__main__':
        if filepath is None:
            raise NameLookupError("No file path given while module is None or '__main__'")
        obj, module = import_module_from_filepath(filepath)
    else:
        try:
            obj = importlib.import_module(module)
        except ModuleNotFoundError:
            raise NameLookupError("No module named '%s'" % (module,))

    walked = []
    for part in qualname.split("."):
        walked.append(part)
        try:
            obj = attr_getter(obj, part)
        except AttributeError:
            raise NameLookupError(
                "Module '%s' has no attribute '%s'" % (module, ".".join(walked))
            )
    return obj


def pascal_case(s: str) -> str:
    return "".join(
        a[0].upper() + a[1:] for a in re.split("([^a-zA-Z0-9])", s) if a.isalnum()
    )
