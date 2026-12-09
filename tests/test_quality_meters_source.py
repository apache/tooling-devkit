# Licensed to the Apache Software Foundation (ASF) under one
# or more contributor license agreements.  See the NOTICE file
# distributed with this work for additional information
# regarding copyright ownership.  The ASF licenses this file
# to you under the Apache License, Version 2.0 (the
# "License"); you may not use this file except in compliance
# with the License.  You may obtain a copy of the License at
#
#   http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing,
# software distributed under the License is distributed on an
# "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY
# KIND, either express or implied.  See the License for the
# specific language governing permissions and limitations
# under the License.
"""Where the quality meters look for a repository's own Python code: `app`, unless its devkit.conf names another
directory with `DEVKIT_PACKAGE`, as a library under src/ does. A meter that looked in app/ there would read nothing
and say the ratchet holds."""

from __future__ import annotations

import importlib.util
import pathlib
import sys
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    import types

_CI = pathlib.Path(__file__).resolve().parent.parent / "scripts" / "ci"


def _load(name: str) -> types.ModuleType:
    spec = importlib.util.spec_from_file_location(name, _CI / f"{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


meters = _load("quality_meters")


@pytest.fixture
def tree(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> pathlib.Path:
    monkeypatch.setattr(meters, "TREE", tmp_path)
    return tmp_path


def _long(path: pathlib.Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("x = 1\n" * (meters.MAX_LINES + 1))


def test_without_devkit_source_the_code_is_in_app(tree: pathlib.Path) -> None:
    _long(tree / "app" / "long.py")
    (tree / "devkit.conf").write_text("DEVKIT_SERVICE=svc\n")

    assert meters._source() == "app"
    assert meters.file_length() == {"app/long.py": meters.MAX_LINES + 1}


def test_devkit_source_is_where_the_code_is_measured(tree: pathlib.Path) -> None:
    _long(tree / "src" / "pkg" / "long.py")
    _long(tree / "app" / "elsewhere.py")
    (tree / "devkit.conf").write_text("DEVKIT_SERVICE=lib\nDEVKIT_PACKAGE=src/pkg\n")

    assert meters._sources(meters._source(), "scripts", "server.py") == [str(tree / "src" / "pkg")]
    assert meters.file_length() == {"src/pkg/long.py": meters.MAX_LINES + 1}


def test_the_tree_measured_says_where_its_code_is_not_this_checkout(tree: pathlib.Path) -> None:
    """A base is measured in a checkout of its own: its devkit.conf, not this one's, says where its code is."""
    assert meters._source() == "app"
    (tree / "devkit.conf").write_text("DEVKIT_PACKAGE=lib\n")

    assert meters._source() == "lib"
