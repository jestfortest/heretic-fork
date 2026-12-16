# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026  Philipp Emanuel Weidmann <pew@worldwidemann.com> + contributors

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pydantic import ValidationError

from heretic.config import ScorerConfig, Settings


class ScorerConfigTests(unittest.TestCase):
    def test_accepts_slug_like_instance_name(self) -> None:
        config = ScorerConfig(
            plugin="heretic.scorers.keyword_rate.KeywordRate",
            optimization="minimize",
            instance_name="small-1",
        )

        self.assertEqual(config.instance_name, "small-1")

    def test_rejects_empty_instance_name(self) -> None:
        with self.assertRaises(ValidationError):
            ScorerConfig(
                plugin="heretic.scorers.keyword_rate.KeywordRate",
                optimization="minimize",
                instance_name=" \t",
            )

    def test_rejects_whitespace_in_instance_name(self) -> None:
        for instance_name in ["small name", "small\tname", "small\nname"]:
            with self.subTest(instance_name=instance_name):
                with self.assertRaisesRegex(
                    ValidationError, "whitespace is not allowed"
                ):
                    ScorerConfig(
                        plugin="heretic.scorers.keyword_rate.KeywordRate",
                        optimization="minimize",
                        instance_name=instance_name,
                    )

    def test_rejects_dot_in_instance_name(self) -> None:
        with self.assertRaisesRegex(ValidationError, "'\\.' is not allowed"):
            ScorerConfig(
                plugin="heretic.scorers.keyword_rate.KeywordRate",
                optimization="minimize",
                instance_name="small.name",
            )


class ModelValidateInitOnlyTests(unittest.TestCase):
    def validate(
        self, values: dict, config_toml: str, argv: tuple[str, ...] = ("heretic",)
    ) -> Settings:
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, "config.toml").write_text(config_toml)
            previous_directory = os.getcwd()
            os.chdir(directory)
            try:
                with patch.object(sys, "argv", list(argv)):
                    return Settings.model_validate_init_only(
                        values, Settings(model="current")
                    )
            finally:
                os.chdir(previous_directory)

    def test_keeps_plugin_tables_from_values(self) -> None:
        settings = self.validate(
            {
                "model": "model",
                "modifier": {"Abliteration": {"row_normalization": "pre"}},
            },
            'save_directory = "toml"\n'
            "[modifier.Abliteration]\nwinsorization_quantile = 0.5\n",
            ("heretic", "--save-directory", "current"),
        )

        self.assertEqual(
            settings.model_extra,
            {"modifier": {"Abliteration": {"row_normalization": "pre"}}},
        )
        # Settings with exclude=True come from the current settings.
        self.assertEqual(settings.save_directory, "current")

    def test_drops_plugin_tables_missing_from_values(self) -> None:
        settings = self.validate(
            {"model": "model"},
            "[modifier.Abliteration]\nwinsorization_quantile = 0.5\n",
        )

        self.assertEqual(settings.model_extra, {})

    def test_other_sources_do_not_override_values(self) -> None:
        values = {
            "model": "model",
            "n_trials": 50,
            "max_response_length": 60,
            "n_startup_trials": 20,
        }

        with patch.dict(os.environ, {"HERETIC_MAX_RESPONSE_LENGTH": "9"}):
            settings = self.validate(
                values,
                "n_trials = 7\n",
                ("heretic", "--n-startup-trials", "3"),
            )

        for name, value in values.items():
            self.assertEqual(getattr(settings, name), value)

    def test_settings_missing_from_values_get_defaults(self) -> None:
        with patch.dict(os.environ, {"HERETIC_MAX_RESPONSE_LENGTH": "9"}):
            settings = self.validate(
                {"model": "model"},
                "n_trials = 7\n",
                ("heretic", "--n-startup-trials", "3"),
            )

        for name in ["n_trials", "max_response_length", "n_startup_trials"]:
            self.assertEqual(
                getattr(settings, name), Settings.model_fields[name].default
            )

    def test_keeps_top_level_tables_from_values(self) -> None:
        settings = self.validate(
            {"model": "model", "max_memory": {"0": "20GiB"}},
            'max_memory = { "1" = "8GiB" }\n',
        )

        self.assertEqual(settings.max_memory, {"0": "20GiB"})


class WorkflowSettingsTests(unittest.TestCase):
    def test_accepts_valid_model_action(self) -> None:
        for action in ["save", "upload", "chat", "benchmark", "exit"]:
            with self.subTest(action=action):
                with patch("sys.argv", ["heretic", "--model-action", action]):
                    settings = Settings(model="dummy")
                self.assertEqual(settings.model_action, action)

    def test_rejects_invalid_model_action(self) -> None:
        with patch("sys.argv", ["heretic", "--model-action", "Save"]):
            with self.assertRaises(ValidationError):
                Settings(model="dummy")

    def test_rejects_invalid_checkpoint_action(self) -> None:
        with patch("sys.argv", ["heretic", "--checkpoint-action", "delete"]):
            with self.assertRaises(ValidationError):
                Settings(model="dummy")

    def test_accepts_valid_checkpoint_action(self) -> None:
        for action in ["continue", "restart", "exit"]:
            with self.subTest(action=action):
                with patch("sys.argv", ["heretic", "--checkpoint-action", action]):
                    settings = Settings(model="dummy")
                self.assertEqual(settings.checkpoint_action, action)

    def test_trial_selection_defaults_to_none(self) -> None:
        with patch("sys.argv", ["heretic"]):
            settings = Settings(model="dummy")
        self.assertIsNone(settings.trial_selection)

    def test_trial_selection_from_cli(self) -> None:
        with patch("sys.argv", ["heretic", "--trial-selection", "refusals"]):
            settings = Settings(model="dummy")
        self.assertEqual(settings.trial_selection, ["refusals"])

    def test_trial_selection_position_from_cli(self) -> None:
        with patch("sys.argv", ["heretic", "--trial-selection", "1"]):
            settings = Settings(model="dummy")
        self.assertEqual(settings.trial_selection, ["1"])

    def test_trial_selection_optimal_from_cli(self) -> None:
        with patch("sys.argv", ["heretic", "--trial-selection", "optimal"]):
            settings = Settings(model="dummy")
        self.assertEqual(settings.trial_selection, ["optimal"])

    def test_trial_selection_best_from_config(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, "config.toml").write_text('trial_selection = "best"\n')
            previous_directory = os.getcwd()
            os.chdir(directory)
            try:
                with patch("sys.argv", ["heretic"]):
                    settings = Settings(model="dummy")
            finally:
                os.chdir(previous_directory)

        self.assertEqual(settings.trial_selection, ["best"])

    def test_trial_selection_max_defaults_to_kl_limit(self) -> None:
        with patch("sys.argv", ["heretic"]):
            settings = Settings(model="dummy")
        self.assertEqual(settings.trial_selection_max, {"KL divergence": 0.5})

    def test_trial_selection_max_from_config(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, "config.toml").write_text(
                'trial_selection = "optimal"\n'
                '[trial_selection_max]\n'
                '"KL divergence" = 0.5\n'
            )
            previous_directory = os.getcwd()
            os.chdir(directory)
            try:
                with patch("sys.argv", ["heretic"]):
                    settings = Settings(model="dummy")
            finally:
                os.chdir(previous_directory)

        self.assertEqual(settings.trial_selection, ["optimal"])
        self.assertEqual(settings.trial_selection_max, {"KL divergence": 0.5})

    def test_trial_selection_max_from_cli(self) -> None:
        with patch(
            "sys.argv",
            ["heretic", "--trial-selection-max", '{"KL divergence": 0.5}'],
        ):
            settings = Settings(model="dummy")
        self.assertEqual(settings.trial_selection_max, {"KL divergence": 0.5})

    def test_trial_selection_max_key_value_from_cli(self) -> None:
        with patch(
            "sys.argv",
            ["heretic", "--trial-selection-max", "KL divergence=0.5"],
        ):
            settings = Settings(model="dummy")
        self.assertEqual(settings.trial_selection_max, {"KL divergence": 0.5})

    def test_trial_selection_chain_from_cli(self) -> None:
        with patch(
            "sys.argv",
            ["heretic", "--trial-selection", "refusals", "--trial-selection", "KL divergence"],
        ):
            settings = Settings(model="dummy")
        self.assertEqual(settings.trial_selection, ["refusals", "KL divergence"])

    def test_trial_selection_from_config(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, "config.toml").write_text('trial_selection = "KL divergence"\n')
            previous_directory = os.getcwd()
            os.chdir(directory)
            try:
                with patch("sys.argv", ["heretic"]):
                    settings = Settings(model="dummy")
            finally:
                os.chdir(previous_directory)

        self.assertEqual(settings.trial_selection, ["KL divergence"])

    def test_trial_selection_chain_from_config(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, "config.toml").write_text(
                'trial_selection = ["refusals", "KL divergence"]\n'
            )
            previous_directory = os.getcwd()
            os.chdir(directory)
            try:
                with patch("sys.argv", ["heretic"]):
                    settings = Settings(model="dummy")
            finally:
                os.chdir(previous_directory)

        self.assertEqual(settings.trial_selection, ["refusals", "KL divergence"])

    def test_trial_selection_from_init_kwarg(self) -> None:
        with patch("sys.argv", ["heretic"]):
            settings = Settings(model="dummy", trial_selection="refusals")
        self.assertEqual(settings.trial_selection, ["refusals"])

    def test_mode_flags_default_to_false(self) -> None:
        with patch("sys.argv", ["heretic"]):
            settings = Settings(model="dummy")
        self.assertFalse(settings.non_interactive)
        self.assertFalse(settings.numbered_menu)

    def test_mode_flags_from_cli(self) -> None:
        with patch("sys.argv", ["heretic", "--non-interactive", "--numbered-menu"]):
            settings = Settings(model="dummy")
        self.assertTrue(settings.non_interactive)
        self.assertTrue(settings.numbered_menu)

    def test_selection_menu_defaults_to_enabled(self) -> None:
        with patch("sys.argv", ["heretic"]):
            settings = Settings(model="dummy")
        self.assertTrue(settings.selection_menu)
        self.assertFalse(settings.numbered_menu)

    def test_no_selection_menu_enables_numbered_menu(self) -> None:
        with patch("sys.argv", ["heretic", "--no-selection-menu"]):
            settings = Settings(model="dummy")
        self.assertFalse(settings.selection_menu)
        self.assertTrue(settings.numbered_menu)

    def test_selection_menu_from_config_enables_numbered_menu(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, "config.toml").write_text("selection_menu = false\n")
            previous_directory = os.getcwd()
            os.chdir(directory)
            try:
                with patch("sys.argv", ["heretic"]):
                    settings = Settings(model="dummy")
            finally:
                os.chdir(previous_directory)

        self.assertFalse(settings.selection_menu)
        self.assertTrue(settings.numbered_menu)

    def test_selection_menu_excluded_from_serialization(self) -> None:
        with patch("sys.argv", ["heretic", "--no-selection-menu"]):
            settings = Settings(model="dummy")
        self.assertNotIn("selection_menu", settings.model_dump())

    def test_benchmark_settings_from_config(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, "config.toml").write_text(
                'model_action = "benchmark"\n'
                'benchmarks_to_run = ["mmlu", "hellaswag"]\n'
                "benchmark_original_model = true\n"
            )
            previous_directory = os.getcwd()
            os.chdir(directory)
            try:
                with patch("sys.argv", ["heretic"]):
                    settings = Settings(model="dummy")
            finally:
                os.chdir(previous_directory)

        self.assertEqual(settings.benchmarks_to_run, ["mmlu", "hellaswag"])
        self.assertTrue(settings.benchmark_original_model)
        self.assertEqual(settings.model_action, "benchmark")


class ConfigFileSelectionTests(unittest.TestCase):
    def settings(
        self, config_files: dict[str, str], heretic_config: str | None = None
    ) -> Settings:
        with tempfile.TemporaryDirectory() as directory:
            for name, content in config_files.items():
                Path(directory, name).write_text(content)

            environment = {
                key: value
                for key, value in os.environ.items()
                if not key.startswith("HERETIC_")
            }
            if heretic_config is not None:
                environment["HERETIC_CONFIG_FILE"] = heretic_config

            previous_directory = os.getcwd()
            os.chdir(directory)
            try:
                with (
                    patch.dict(os.environ, environment, clear=True),
                    patch("sys.argv", ["heretic"]),
                ):
                    return Settings(model="dummy")
            finally:
                os.chdir(previous_directory)

    def test_environment_variable_selects_file(self) -> None:
        settings = self.settings({"custom.toml": "n_trials = 42\n"}, "custom.toml")

        self.assertEqual(settings.n_trials, 42)

    def test_default_config_toml_still_loaded(self) -> None:
        settings = self.settings({"config.toml": "n_trials = 42\n"})

        self.assertEqual(settings.n_trials, 42)

    def test_missing_default_config_file_is_silent(self) -> None:
        settings = self.settings({})

        self.assertEqual(settings.n_trials, Settings.model_fields["n_trials"].default)

    def test_missing_configured_file_aborts(self) -> None:
        with self.assertRaisesRegex(SystemExit, "does not exist"):
            self.settings({}, "missing.toml")

    def test_configured_default_file_missing_aborts(self) -> None:
        # Unlike a missing implicit default, this counts as a configuration error.
        with self.assertRaisesRegex(SystemExit, "does not exist"):
            self.settings({}, "config.toml")


class SettingsUploadTagsTests(unittest.TestCase):
    def test_default_upload_tags(self) -> None:
        with patch("sys.argv", ["heretic"]):
            settings = Settings(model="dummy")
            self.assertEqual(
                settings.upload_tags,
                ["uncensored", "decensored", "abliterated"],
            )

    def test_custom_upload_tags_override(self) -> None:
        with patch("sys.argv", ["heretic"]):
            settings = Settings(model="dummy", upload_tags=["custom-tag", "experiment"])
            self.assertEqual(settings.upload_tags, ["custom-tag", "experiment"])

    def test_empty_upload_tags(self) -> None:
        with patch("sys.argv", ["heretic"]):
            settings = Settings(model="dummy", upload_tags=[])
            self.assertEqual(settings.upload_tags, [])

    def test_upload_tags_from_cli(self) -> None:
        with patch("sys.argv", ["heretic", "--upload-tags", '["cli-tag", "test"]']):
            settings = Settings(model="dummy")
            self.assertEqual(settings.upload_tags, ["cli-tag", "test"])


if __name__ == "__main__":
    unittest.main()
