"""Typed, frozen config singleton for flext-infra (ADR-005/U18).

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from importlib.resources import files
from os import PathLike, fsdecode
from importlib.resources.abc import Traversable
from pathlib import Path
from typing import override

from flext_cli import FlextCliConfig

from flext_infra._models._config import FlextInfraModelsConfig


class FlextInfraConfig(FlextCliConfig):
    """Declarative flext-infra config loaded and validated once."""

    # Direct config.Infra is the only codegen information surface; no accessor
    # method.
    Infra: FlextInfraModelsConfig.Infra

    @classmethod
    def ssot_config_dir(cls) -> Path:
        """Resolve defaults from the installed namespace's owned package data.

        The resource validator raises ``TypeError`` for non-filesystem packages.

        Returns:
            The resulting ``Path``.

        """
        package = files(cls.__module__.partition(".")[0])
        return cls._filesystem_package_path(package) / cls.CONFIG_DIR_NAME

    @staticmethod
    def _filesystem_package_path(package: Traversable | PathLike[str]) -> Path:
        """Validate the native filesystem capability of a package resource.

        Importlib exposes Traversable resources for physical and ZIP packages.
        Config loading requires PathLike; resources without that capability are
        rejected without extraction.

        Args:
            package: The imported package resource, including filesystem paths.

        Returns:
            The package's native filesystem path.

        Raises:
            TypeError: If the package does not expose the native path protocol.

        """
        package = files(cls.__module__.partition(".")[0])
        if not isinstance(package, PathLike):
            msg = "packaged config source requires a filesystem package"
            raise TypeError(msg)
        return Path(fsdecode(package)) / cls.CONFIG_DIR_NAME

    @classmethod
    @override
    def config_files(cls) -> list[Path]:
        """Compose the inherited CLI elections under the infra namespace files.

        The inherited ``Cli`` and ``ProcessIsolation`` obligations are published
        by the flext-cli packaged ``cli.yaml`` and ``process.yaml``; the infra
        files stay authoritative for the namespaces they own.

        Returns:
            The resulting ``list[Path]``.

        """
        own = cls._yaml_files_in(cls.ssot_config_dir())
        return [path for path in FlextCliConfig.config_files() if path not in own] + own

    @classmethod
    def config_sources_for_repository(
        cls,
        repository_root: Path,
        *,
        filename: str,
    ) -> tuple[Path, ...]:
        """Elect exactly the declared file's library, project and local layers.

        The target root and owned filename are injected. No current directory,
        filename ordering or another repository's overrides select a layer.

        Returns:
            Packaged F.yaml, target F.yaml and target F.local.yaml in that order.

        Raises:
            ValueError: If the filename is not one repository-local YAML file.
            FileNotFoundError: If the declared packaged default is absent.

        """
        candidates = cls.config_layer_paths_for_repository(
            repository_root,
            filename=filename,
        )
        library = candidates[0]
        if not library.is_file():
            msg = f"declared packaged config default is missing: {library}"
            raise FileNotFoundError(msg)
        for path in candidates:
            if path.exists() and not path.is_file():
                msg = f"declared config layer is not a regular file: {path}"
                raise ValueError(msg)
        return tuple(dict.fromkeys(path for path in candidates if path.is_file()))

    @classmethod
    def config_layer_paths_for_repository(
        cls,
        repository_root: Path,
        *,
        filename: str,
    ) -> tuple[Path, Path, Path]:
        """Declare ordered config destinations independently of file existence.

        Returns:
            The library, project and local paths used by both reading and migration.

        Raises:
            ValueError: If the root or owned YAML filename is not explicit.

        """
        relative = Path(filename)
        if (
            not repository_root.is_absolute()
            or relative.name != filename
            or relative.suffix != ".yaml"
        ):
            msg = f"config requires an absolute root and one YAML filename: {filename}"
            raise ValueError(msg)
        directory = repository_root / cls.CONFIG_DIR_NAME
        library = cls.ssot_config_dir() / relative
        project = directory / relative
        if project.resolve() == library.resolve():
            project = directory / relative.with_name(f"{relative.stem}.project.yaml")
        return (
            library,
            project,
            directory / relative.with_name(f"{relative.stem}.local.yaml"),
        )


# The public singleton keeps its type through circular facade analysis.
config: FlextInfraConfig = FlextInfraConfig.fetch_global()
"""Pre-instantiated frozen config singleton — ``from flext_infra import config``."""
__all__: list[str] = ["FlextInfraConfig", "config"]
