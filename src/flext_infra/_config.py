"""Typed, frozen config singleton for flext-infra (ADR-005/U18).

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from importlib.resources import files
from os import PathLike
from pathlib import Path
from typing import TYPE_CHECKING, override

from flext_cli import FlextCliConfig, m, t, u

from flext_infra._models._config import FlextInfraModelsConfig

if TYPE_CHECKING:
    from importlib.resources.abc import Traversable


class FlextInfraConfig(FlextCliConfig):
    """Declarative flext-infra config loaded and validated once."""

    # Direct config.Infra is the only codegen information surface; no accessor
    # method.
    Infra: FlextInfraModelsConfig.Infra

    @m.field_validator("Infra", mode="before")
    @classmethod
    def _read_infra(
        cls, value: t.JsonDict | FlextInfraModelsConfig.Infra
    ) -> FlextInfraModelsConfig.Infra:
        """Decode the merged settings document once at the namespace boundary.

        Returns:
            The validated namespace, preserving already typed input.

        """
        if isinstance(value, FlextInfraModelsConfig.Infra):
            return value
        return u.Cli.config_decode(value, FlextInfraModelsConfig.Infra)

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
        if not isinstance(package, PathLike):
            msg = "packaged config source requires a filesystem package"
            raise TypeError(msg)
        return Path(package)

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


if TYPE_CHECKING:
    # The public singleton keeps its type through circular facade analysis.
    config: FlextInfraConfig
    """The frozen config singleton, resolved on first access."""


def __getattr__(name: str) -> FlextInfraConfig:
    """Resolve the published config singleton on first access.

    Nothing is instantiated at import: this module owns the lazy entry and
    calls ``fetch_global`` when the name is read (ADR-016 singleton axiom).

    Returns:
        The frozen config singleton.

    Raises:
        AttributeError: For any other name.

    """
    if name == "config":
        return FlextInfraConfig.fetch_global()
    raise AttributeError(name)


__all__: list[str] = ["FlextInfraConfig", "config"]
