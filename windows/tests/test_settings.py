"""Tests for aquarium settings validation and storage."""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

WINDOWS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WINDOWS))
sys.path.insert(0, str(WINDOWS / "aquarium"))

from resources import asset_directory
from settings import (
    AquariumSettings,
    ValidationError,
    load_settings,
    save_settings,
    settings_path,
    species_names,
)


def _valid(**changes) -> dict:
    data = AquariumSettings().to_dict()
    data.update(changes)
    return data


class SettingsValidationTest(unittest.TestCase):
    def test_defaults_match_the_current_aquarium(self) -> None:
        settings = AquariumSettings()
        self.assertEqual(settings.population, 26)
        self.assertEqual(settings.speed, 1.0)
        self.assertEqual(settings.bubble_density, 1.0)
        self.assertTrue(settings.scenery)
        self.assertEqual(settings.frame_rate, 60)
        self.assertEqual(set(settings.species), set(species_names()))
        self.assertTrue(all(settings.species.values()))
        self.assertEqual(len(species_names()), 10)

    def test_round_trip_keeps_valid_values(self) -> None:
        species = {name: name != "Clownfish" for name in species_names()}
        settings = AquariumSettings.from_dict(
            _valid(population=12, speed=1.5, bubble_density=0, scenery=False, species=species)
        )
        restored = AquariumSettings.from_dict(settings.to_dict())
        self.assertEqual(restored, settings)

    def test_bounds_are_inclusive(self) -> None:
        AquariumSettings.from_dict(_valid(population=0, speed=0.5, bubble_density=0))
        AquariumSettings.from_dict(_valid(population=40, speed=2, bubble_density=2))

    def test_rejects_out_of_range_and_mistyped_values(self) -> None:
        cases = [
            {"population": -1},
            {"population": 41},
            {"population": 26.5},
            {"population": True},
            {"population": "26"},
            {"speed": 0.49},
            {"speed": 2.01},
            {"speed": "1"},
            {"speed": float("nan")},
            {"bubble_density": -0.1},
            {"bubble_density": 2.5},
            {"scenery": "yes"},
            {"scenery": 1},
            {"species": []},
            {"species": {name: 1 for name in species_names()}},
        ]
        for changes in cases:
            with self.assertRaises(ValidationError):
                AquariumSettings.from_dict(_valid(**changes))

    def test_rejects_unknown_missing_and_extra_fields(self) -> None:
        missing = AquariumSettings().to_dict()
        del missing["speed"]
        with self.assertRaises(ValidationError):
            AquariumSettings.from_dict(missing)
        extra = _valid(theme="dark")
        with self.assertRaises(ValidationError):
            AquariumSettings.from_dict(extra)
        species = {name: True for name in species_names()}
        species["Minnow"] = True
        with self.assertRaises(ValidationError):
            AquariumSettings.from_dict(_valid(species=species))
        del species["Minnow"]
        del species["Yellow Tang"]
        with self.assertRaises(ValidationError):
            AquariumSettings.from_dict(_valid(species=species))
        with self.assertRaises(ValidationError):
            AquariumSettings.from_dict([])

    def test_settings_file_uses_local_application_data(self) -> None:
        path = settings_path(Path(r"C:\Users\example\AppData\Local"))
        self.assertEqual(
            path,
            Path(r"C:\Users\example\AppData\Local\Screensavers\Aquarium\settings.json"),
        )

    def test_invalid_file_falls_back_to_defaults_and_save_round_trips(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            file = directory / "settings.json"
            file.write_text("{", encoding="utf-8")
            self.assertEqual(load_settings(file), AquariumSettings())
            missing = directory / "missing.json"
            self.assertEqual(load_settings(missing), AquariumSettings())
            self.assertFalse(missing.exists())
            chosen = AquariumSettings.from_dict(_valid(population=8, scenery=False))
            save_settings(chosen, file)
            self.assertEqual(load_settings(file), chosen)
            self.assertFalse(file.with_suffix(".json.tmp").exists())
            file.write_text(json.dumps({"population": 4}), encoding="utf-8")
            self.assertEqual(load_settings(file), AquariumSettings())

    def test_older_settings_without_frame_rate_stay_at_60(self) -> None:
        saved = AquariumSettings().to_dict()
        del saved["frame_rate"]
        loaded = AquariumSettings.from_dict(saved)
        self.assertEqual(loaded.frame_rate, 60)
        self.assertEqual(AquariumSettings.from_dict(_valid(frame_rate=30)).frame_rate, 30)
        with self.assertRaises(ValidationError):
            AquariumSettings.from_dict(_valid(frame_rate=45))
        with self.assertRaises(ValidationError):
            AquariumSettings.from_dict(_valid(frame_rate=True))

    def test_artwork_is_found_from_another_working_directory(self) -> None:
        pictures = WINDOWS / "aquarium" / "assets"
        previous = Path.cwd()
        try:
            os.chdir(Path.home())
            located = asset_directory()
            self.assertEqual(located, pictures)
            self.assertTrue((located / "reef_background.png").is_file())
            self.assertTrue((located / "yellow_tang_swim.png").is_file())
        finally:
            os.chdir(previous)


if __name__ == "__main__":
    unittest.main()
