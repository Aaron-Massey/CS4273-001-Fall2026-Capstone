# map_storage.py
from __future__ import annotations

import json
import re
from pathlib import Path

from .map_data import MapData, blank_map

MISSIONS_DIR = Path(__file__).resolve().parent / "missions"


def ensure_missions_dir() -> Path:
    # Ensure the folder that stores saved custom missions exists before reading or writing files.
    MISSIONS_DIR.mkdir(parents=True, exist_ok=True)
    return MISSIONS_DIR


def _slugify(text: str) -> str:
    # Convert a user title into a filesystem-safe base name, suitable for JSON filenames.
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", text.strip().lower()).strip("_")
    return slug or "mission"


def _mission_path_from_title(title: str) -> Path:
    # Create a unique mission filename by checking for name collisions and appending a number.
    base = _slugify(title)
    candidate = MISSIONS_DIR / f"{base}.json"
    counter = 2
    while candidate.exists():
        candidate = MISSIONS_DIR / f"{base}_{counter}.json"
        counter += 1
    return candidate


def load_or_create_default_map() -> MapData:
    # The app can always rely on a valid mission directory and a blank map template.
    ensure_missions_dir()
    return blank_map()


def save_custom_mission(
    map_data: MapData,
    title: str,
    description: str,
    existing_path: Path | None = None,
) -> Path:
    # Persist the current map to disk as a JSON mission, including a cleaned title and description.
    ensure_missions_dir()

    # Trim the user-entered text so stored mission metadata stays readable and predictable.
    trimmed_title = title.strip() or "Untitled Mission"
    trimmed_description = " ".join(description.strip().split())
    words = trimmed_description.split()
    if len(words) > 50:
        trimmed_description = " ".join(words[:50])

    # Serialize the runtime map into a dictionary and attach mission metadata for the UI.
    payload = map_data.to_dict()
    payload["name"] = trimmed_title
    payload["metadata"] = dict(payload.get("metadata", {}))
    payload["metadata"]["title"] = trimmed_title
    payload["metadata"]["description"] = trimmed_description

    # Reuse the previous mission path if the map is being updated; otherwise create a new one.
    current_path = existing_path
    if current_path is None:
        current_meta_path = payload["metadata"].get("mission_path")
        if current_meta_path:
            current_path = Path(current_meta_path)

    # Key behavior:
    # - existing mission => overwrite same file
    # - new mission => create a new file
    if current_path is not None:
        target = Path(current_path)
    else:
        target = _mission_path_from_title(trimmed_title)

    payload["metadata"]["mission_path"] = str(target)

    # Write the JSON mission file and update the in-memory map metadata to match the saved file.
    with target.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2)

    map_data.metadata["title"] = trimmed_title
    map_data.metadata["description"] = trimmed_description
    map_data.metadata["mission_path"] = str(target)
    map_data.name = trimmed_title
    return target


def list_custom_missions() -> list[dict[str, object]]:
    # Scan the mission folder and return a lightweight list of saved missions for the launcher UI.
    ensure_missions_dir()
    missions: list[dict[str, object]] = []

    for path in sorted(MISSIONS_DIR.glob("*.json")):
        try:
            with path.open("r", encoding="utf-8") as fh:
                data = json.load(fh)
        except Exception:  # noqa: BLE001, S112 TODO: Make more specific
            # Skip unreadable mission files instead of crashing the launcher.
            continue

        # Pull the user-facing title/description from metadata when available.
        metadata = dict(data.get("metadata", {}))
        title = metadata.get("title") or data.get("name") or path.stem
        description = metadata.get("description") or "No description provided."

        missions.append(
            {
                "title": title,
                "description": description,
                "path": path,
            }
        )

    return missions


def load_custom_mission(path: Path) -> MapData:
    # Rehydrate a mission file back into a MapData object that the editor and runtime can use.
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    mission = MapData.from_dict(data)
    mission.metadata["mission_path"] = str(path)
    return mission


def delete_custom_mission(path: Path) -> bool:
    # Remove a saved mission file from disk and return whether it existed.
    try:
        Path(path).unlink()
        return True
    except FileNotFoundError:
        return False
