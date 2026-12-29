import io
import json
import os
import subprocess
import tempfile
import unittest
from unittest import mock

import use_model

PROFILES = {
    "work": {"harness": "claude", "model": "anthropic/claude-sonnet-5"},
    "deep": {"harness": "claude", "model": "anthropic/claude-opus-5"},
    "pi-opus": {"harness": "pi", "model": "smig-chat/anthropic/claude-opus-5"},
    "cx": {"harness": "codex", "model": "gpt-9-sol", "description": "night shift"},
}


class MatchTest(unittest.TestCase):
    def match(self, *words):
        return use_model.match(PROFILES, use_model.parse_words(list(words)))

    def test_model_term(self):
        self.assertEqual(self.match("sonnet"), ["work"])

    def test_harness_word_narrows(self):
        self.assertEqual(self.match("opus", "in", "pi", "on", "smig"), ["pi-opus"])

    def test_tier_word(self):
        self.assertEqual(self.match("strong", "claude"), ["deep"])

    def test_description_matches(self):
        self.assertEqual(self.match("night"), ["cx"])

    def test_claude_code_names_the_tool(self):
        for words in (["sonnet", "on", "smig", "in", "claude", "code"], ["sonnet", "Claude-Code"]):
            self.assertEqual(self.match(*words), ["work"])

    def test_two_harnesses_refused(self):
        with self.assertRaises(use_model.Error):
            self.match("claude", "pi")


class ChooseModelTest(unittest.TestCase):
    IDS = [
        "bedrock/us.anthropic.claude-opus-4-1",
        "anthropic/claude-opus-4-8",
        "anthropic/claude-opus-5-6",
        "bedrock/global.anthropic.claude-opus-5-6",
        "anthropic/claude-sonnet-5-6",
        "openai/gpt-6-sol",
    ]

    def choose(self, *words, ids=None):
        return use_model.choose_model(ids or self.IDS, use_model.parse_words(list(words)))

    def test_newest_version_and_direct_route(self):
        self.assertEqual(self.choose("opus"), "anthropic/claude-opus-5-6")

    def test_several_families_refused(self):
        with self.assertRaisesRegex(use_model.Error, "several"):
            self.choose("5-6")

    def test_plain_model_wins_over_its_variants(self):
        ids = ["a/gemini-4-flash-lite", "a/gemini-3-flash", "a/gemini-4-flash", "a/gemini-4-flash-image"]
        self.assertEqual(self.choose("gemini", "flash", ids=ids), "a/gemini-4-flash")

    def test_variants_stay_reachable(self):
        ids = ["a/gemini-4-flash", "a/gemini-4-flash-lite"]
        self.assertEqual(self.choose("lite", ids=ids), "a/gemini-4-flash-lite")

    def test_nothing_fits(self):
        with self.assertRaisesRegex(use_model.Error, "no model"):
            self.choose("nemotron")


class LaunchTest(unittest.TestCase):
    ENV = {"PATH": "/bin", "ANTHROPIC_API_KEY": "personal", "CLAUDE_CODE_OAUTH_TOKEN": "login"}

    def plan(self, profile, extra=()):
        return use_model.launch_plan(profile, self.ENV, lambda: "smig-key", list(extra))

    def test_claude_on_smig_points_at_the_gateway_and_drops_other_logins(self):
        argv, env = self.plan({"harness": "claude", "gateway": "smig", "model": "anthropic/claude-opus-5"})
        self.assertEqual(argv, ["claude", "--model", "anthropic/claude-opus-5"])
        self.assertEqual(env["ANTHROPIC_BASE_URL"], "https://smig.ml.scale.com")
        self.assertEqual(env["ANTHROPIC_AUTH_TOKEN"], "smig-key")
        self.assertNotIn("ANTHROPIC_API_KEY", env)
        self.assertNotIn("CLAUDE_CODE_OAUTH_TOKEN", env)

    def test_pi_on_smig_gets_the_key_variable_only(self):
        argv, env = self.plan({"harness": "pi", "gateway": "smig", "model": "smig-chat/openai/gpt-9"}, ["-p", "hi"])
        self.assertEqual(argv, ["pi", "--model", "smig-chat/openai/gpt-9", "--provider", "smig-chat", "-p", "hi"])
        self.assertEqual(env["AIDEV_SMIG_API_KEY"], "smig-key")
        self.assertNotIn("ANTHROPIC_AUTH_TOKEN", env)

    def test_codex_on_smig_names_the_provider(self):
        argv, env = self.plan({"harness": "codex", "gateway": "smig", "model": "openai/gpt-9-sol"}, ["exec", "hi"])
        self.assertEqual(argv[:3], ["codex", "--model", "openai/gpt-9-sol"])
        self.assertIn("model_provider=smig", argv)
        self.assertTrue(any(a.startswith("model_providers.smig={") and 'wire_api="responses"' in a for a in argv))
        self.assertEqual(argv[-2:], ["exec", "hi"])
        self.assertEqual(env["AIDEV_SMIG_API_KEY"], "smig-key")
        self.assertFalse(any("smig-key" in a for a in argv))
        self.assertNotIn("ANTHROPIC_AUTH_TOKEN", env)

    def test_own_profile_leaves_the_environment_alone(self):
        def no_key():
            raise AssertionError("key read")

        argv, env = use_model.launch_plan(
            {"harness": "codex", "args": ["--search"], "env": {"A": "1"}}, self.ENV, no_key, [])
        self.assertEqual(argv, ["codex", "--search"])
        self.assertEqual(env, {**self.ENV, "A": "1"})


class BuildTest(unittest.TestCase):
    IDS = [
        "anthropic/claude-opus-5-6", "anthropic/claude-sonnet-5-6", "anthropic/claude-sonnet-4-6",
        "bedrock/nvidia.nemotron-super-3-120b", "openai/gpt-9-sol", "bedrock/global.openai.gpt-9-sol",
    ]

    def build(self, *words, default_harness=None):
        return use_model.build_profile(use_model.parse_words(list(words)), self.IDS, {}, default_harness)

    def test_claude_profile_pins_its_background_models(self):
        name, profile = self.build("opus")
        self.assertEqual(name, "claude-opus-5-6")
        self.assertEqual(profile["gateway"], "smig")
        self.assertEqual(profile["env"]["ANTHROPIC_DEFAULT_OPUS_MODEL"], "anthropic/claude-opus-5-6")
        self.assertEqual(profile["env"]["ANTHROPIC_DEFAULT_SONNET_MODEL"], "anthropic/claude-sonnet-5-6")
        self.assertEqual(profile["env"]["ANTHROPIC_DEFAULT_HAIKU_MODEL"], "anthropic/claude-sonnet-5-6")

    def test_claude_cannot_use_other_models(self):
        with self.assertRaisesRegex(use_model.Error, "pi"):
            self.build("nemotron")

    def test_pi_takes_any_model(self):
        name, profile = self.build("nemotron", default_harness="pi")
        self.assertEqual(profile["model"], "smig-chat/bedrock/nvidia.nemotron-super-3-120b")
        self.assertEqual(name, "pi-nemotron-super-3-120b")

    def test_codex_takes_the_direct_openai_model(self):
        name, profile = self.build("sol", "in", "codex")
        self.assertEqual(name, "codex-gpt-9-sol")
        self.assertEqual(profile["model"], "openai/gpt-9-sol")
        self.assertEqual(profile["gateway"], "smig")

    def test_default_codex_profile_picks_the_tool(self):
        self.assertEqual(self.build("sol", default_harness="codex")[1]["harness"], "codex")

    def test_codex_cannot_use_other_models(self):
        with self.assertRaisesRegex(use_model.Error, "OpenAI"):
            self.build("opus", "in", "codex")

    def test_agy_needs_a_written_profile(self):
        with self.assertRaisesRegex(use_model.Error, "config"):
            self.build("agy", "sol")


class ConfigTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = os.path.join(folder.name, "sub", "config.toml")

    def test_saves_into_a_missing_file_and_keeps_what_is_there(self):
        profile = {"harness": "claude", "model": "m", "env": {"K": "v"}, "description": 'say "hi"'}
        use_model.save_profile(self.path, "one", profile)
        use_model.save_profile(self.path, "two.dot", {"harness": "pi"})
        cfg = use_model.load(self.path)
        self.assertEqual(cfg["profiles"]["one"], profile)
        self.assertEqual(cfg["profiles"]["two.dot"], {"harness": "pi"})

    def test_default_replaces_only_the_top_level_line(self):
        use_model.save_profile(self.path, "one", {"harness": "claude"})
        with open(self.path, "a") as f:
            f.write("# keep me\n")
        use_model.set_default(self.path, "one")
        use_model.set_default(self.path, "one")
        with open(self.path) as f:
            text = f.read()
        self.assertEqual(text.count("default ="), 1)
        self.assertIn("# keep me", text)
        self.assertEqual(use_model.load(self.path)["default"], "one")

    def test_bad_profile_is_named(self):
        os.makedirs(os.path.dirname(self.path))
        with open(self.path, "w") as f:
            f.write('[profiles.x]\nharness = "vim"\n')
        with self.assertRaisesRegex(use_model.Error, "x"):
            use_model.load(self.path)


class PiModelsTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = os.path.join(folder.name, "models.json")

    def read(self):
        with open(self.path) as f:
            return json.load(f)["providers"]

    def test_adds_provider_then_models_once(self):
        for model in ("a/one", "a/two", "a/one"):
            use_model.add_pi_model(self.path, model)
        provider = self.read()["smig-chat"]
        self.assertEqual(provider["baseUrl"], "https://smig.ml.scale.com/v1")
        self.assertEqual(provider["apiKey"], "$AIDEV_SMIG_API_KEY")
        self.assertEqual([m["id"] for m in provider["models"]], ["a/one", "a/two"])

    def test_refuses_a_provider_pointing_elsewhere(self):
        with open(self.path, "w") as f:
            json.dump({"providers": {"smig-chat": {"baseUrl": "https://other"}}}, f)
        with self.assertRaisesRegex(use_model.Error, "smig-chat"):
            use_model.add_pi_model(self.path, "a/one")


class CommandTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.config = os.path.join(folder.name, "config.toml")
        self.models = os.path.join(folder.name, "models.json")
        self.launched = []
        self.out = io.StringIO()
        for patcher in (
            mock.patch.object(use_model, "fetch_models", lambda key: BuildTest.IDS),
            mock.patch.object(use_model, "smig_key", lambda: "smig-key"),
            mock.patch.object(use_model, "exec_tool", lambda argv, env: self.launched.append(argv)),
            mock.patch.dict(os.environ, {"PI_CODING_AGENT_DIR": folder.name}),
            mock.patch("sys.stdin.isatty", lambda: False),
            mock.patch("sys.stdout", self.out),
            mock.patch("sys.stderr", self.out),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def run_tool(self, *argv):
        return use_model.main(["-c", self.config, *argv])

    def test_words_build_a_profile_once_then_reuse_it(self):
        self.assertEqual(self.run_tool("opus", "on", "smig", "--yes"), 0)
        self.assertEqual(self.run_tool("opus", "--default", "--", "-p", "hi"), 0)
        self.assertEqual(self.launched, [
            ["claude", "--model", "anthropic/claude-opus-5-6"],
            ["claude", "--model", "anthropic/claude-opus-5-6", "-p", "hi"],
        ])
        cfg = use_model.load(self.config)
        self.assertEqual(list(cfg["profiles"]), ["claude-opus-5-6"])
        self.assertEqual(cfg["default"], "claude-opus-5-6")

    def test_without_yes_or_a_terminal_nothing_is_written(self):
        self.assertEqual(self.run_tool("opus"), 2)
        self.assertIn("--yes", self.out.getvalue())
        self.assertFalse(os.path.exists(self.config))
        self.assertEqual(self.launched, [])

    def test_pi_launch_registers_the_model_with_pi(self):
        self.assertEqual(self.run_tool("nemotron", "pi", "--yes"), 0)
        with open(self.models) as f:
            models = json.load(f)["providers"]["smig-chat"]["models"]
        self.assertEqual([m["id"] for m in models], ["bedrock/nvidia.nemotron-super-3-120b"])

    def test_several_matches_without_a_terminal_are_listed(self):
        for name in ("a", "b"):
            use_model.save_profile(self.config, name, {"harness": "claude", "model": "opus"})
        self.assertEqual(self.run_tool("opus"), 2)
        self.assertIn("a, b", self.out.getvalue())

    def test_unknown_flag(self):
        self.assertEqual(self.run_tool("--resume", "x"), 2)


class MakefileTest(unittest.TestCase):
    ROOT = os.path.dirname(os.path.abspath(__file__))

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.bin = folder.name

    def make(self, target):
        return subprocess.run(
            ["make", "-s", "-C", self.ROOT, target, f"BIN={self.bin}"], capture_output=True, text=True)

    def test_install_twice_then_uninstall(self):
        self.assertEqual(self.make("install").returncode, 0)
        self.assertEqual(self.make("install").returncode, 0)
        for name in ("use", "use-model"):
            help_text = subprocess.run([os.path.join(self.bin, name), "-h"], capture_output=True, text=True)
            self.assertIn("use opus", help_text.stdout)
        self.assertEqual(self.make("uninstall").returncode, 0)
        self.assertEqual(os.listdir(self.bin), [])

    def test_someone_elses_use_is_left_alone(self):
        path = os.path.join(self.bin, "use")
        with open(path, "w") as f:
            f.write("mine")
        self.assertNotEqual(self.make("install").returncode, 0)
        self.make("uninstall")
        with open(path) as f:
            self.assertEqual(f.read(), "mine")
        self.assertEqual(os.listdir(self.bin), ["use"])


if __name__ == "__main__":
    unittest.main()
