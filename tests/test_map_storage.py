from pathlib import Path

import grid_sim.map_storage as storage
from grid_sim.map_data import blank_map


def test_save_load_delete_custom_mission(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "MISSIONS_DIR", tmp_path)
    map_data = blank_map("Original")

    path = storage.save_custom_mission(
        map_data,
        "  Rescue  Mission  ",
        "  Keep  people safe ",
        existing_path=None,
    )

    assert path.parent == tmp_path
    assert map_data.name == "Rescue  Mission"
    loaded = storage.load_custom_mission(path)
    assert loaded.name == "Rescue  Mission"
    assert loaded.metadata["description"] == "Keep people safe"
    assert storage.list_custom_missions()[0]["title"] == "Rescue  Mission"
    assert storage.delete_custom_mission(path)
    assert not path.exists()
    assert not storage.delete_custom_mission(path)


def test_save_overwrites_existing_path(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "MISSIONS_DIR", tmp_path)
    target = tmp_path / "existing.json"
    map_data = blank_map("Existing")

    saved = storage.save_custom_mission(
        map_data,
        "Updated",
        "Description",
        existing_path=target,
    )

    assert saved == target
    assert storage.load_custom_mission(target).name == "Updated"
