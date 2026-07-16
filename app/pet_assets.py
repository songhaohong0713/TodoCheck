"""Manifest-backed pet resource packs."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path


DEFAULT_PET_ID = "chicken_default"
_VALID_ID = re.compile(r"^[a-z][a-z0-9_]*$")


class PetAssetError(ValueError):
    """Raised when a pet resource pack cannot be loaded safely."""


@dataclass(frozen=True)
class PetManifest:
    pet_id: str
    display_name: str
    version: int
    canvas: tuple[int, int]
    baseline: int
    display_size: int
    states: dict[str, tuple[str, ...]]


@dataclass(frozen=True)
class PetPack:
    manifest: PetManifest
    directory: Path
    warning: str | None = None

    def frames(self, state: str) -> tuple[Path, ...]:
        """Return a state's frames, falling back to idle when it is absent."""
        filenames = self.manifest.states.get(state, self.manifest.states["idle"])
        return tuple(self.directory / filename for filename in filenames)


class PetAssetLoader:
    def __init__(self, root: Path):
        self.root = Path(root)

    def load(self, pet_id: str) -> PetPack:
        """Load ``pet_id`` or return the default pack with a warning."""
        try:
            return self._load_exact(pet_id)
        except PetAssetError as error:
            if pet_id == DEFAULT_PET_ID:
                raise
            try:
                default = self._load_exact(DEFAULT_PET_ID)
            except PetAssetError as default_error:
                raise PetAssetError(
                    f"Unable to load pet pack {pet_id!r}; default pack is invalid: "
                    f"{default_error}"
                ) from default_error
            return PetPack(
                manifest=default.manifest,
                directory=default.directory,
                warning=f"Unable to load pet pack {pet_id!r}: {error}",
            )

    def _load_exact(self, pet_id: str) -> PetPack:
        if not isinstance(pet_id, str) or not _VALID_ID.fullmatch(pet_id):
            raise PetAssetError(f"Invalid pet id: {pet_id!r}")

        pack_dir = self.root / pet_id
        manifest_path = pack_dir / "manifest.json"
        try:
            data = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as error:
            raise PetAssetError(f"Cannot read {manifest_path}: {error}") from error

        manifest = self._validate_manifest(data, pet_id, pack_dir)
        return PetPack(manifest=manifest, directory=pack_dir)

    @staticmethod
    def _validate_manifest(data: object, pet_id: str, pack_dir: Path) -> PetManifest:
        if not isinstance(data, dict):
            raise PetAssetError("Manifest root must be an object")
        if data.get("pet_id") != pet_id or not _VALID_ID.fullmatch(str(data.get("pet_id", ""))):
            raise PetAssetError("Manifest pet_id must be valid and match its directory")

        display_name = data.get("display_name")
        version = data.get("version")
        canvas = data.get("canvas")
        baseline = data.get("baseline")
        display_size = data.get("display_size")
        states = data.get("states")
        if not isinstance(display_name, str) or not display_name.strip():
            raise PetAssetError("display_name must be a non-empty string")
        if not _positive_int(version):
            raise PetAssetError("version must be a positive integer")
        if (
            not isinstance(canvas, list)
            or len(canvas) != 2
            or not all(_positive_int(value) for value in canvas)
        ):
            raise PetAssetError("canvas must contain two positive integers")
        if not isinstance(baseline, int) or isinstance(baseline, bool) or not 0 <= baseline <= canvas[1]:
            raise PetAssetError("baseline must fall within the canvas")
        if not _positive_int(display_size):
            raise PetAssetError("display_size must be a positive integer")
        if not isinstance(states, dict):
            raise PetAssetError("states must be an object")
        idle = states.get("idle")
        if not isinstance(idle, list) or not idle:
            raise PetAssetError("states.idle must contain at least one frame")

        validated_states: dict[str, tuple[str, ...]] = {}
        resolved_pack = pack_dir.resolve()
        for state, filenames in states.items():
            if not isinstance(state, str) or not _VALID_ID.fullmatch(state):
                raise PetAssetError(f"Invalid state id: {state!r}")
            if not isinstance(filenames, list) or not filenames:
                raise PetAssetError(f"State {state!r} must contain at least one frame")
            checked: list[str] = []
            for filename in filenames:
                if not isinstance(filename, str) or not filename:
                    raise PetAssetError(f"Invalid frame path in state {state!r}")
                frame = (pack_dir / filename).resolve()
                if not frame.is_relative_to(resolved_pack) or not frame.is_file():
                    raise PetAssetError(f"Unsafe or missing frame path: {filename!r}")
                checked.append(filename)
            validated_states[state] = tuple(checked)

        return PetManifest(
            pet_id=pet_id,
            display_name=display_name,
            version=version,
            canvas=(canvas[0], canvas[1]),
            baseline=baseline,
            display_size=display_size,
            states=validated_states,
        )


def _positive_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0
