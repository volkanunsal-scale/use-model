# use-model

Start Claude Code or pi on a SMIG model by naming it:

```sh
use-model opus            # Claude on the newest Opus
use-model sonnet in pi    # pi on the newest Sonnet
use-model                 # pick from your saved profiles
```

The first time, `use-model` asks SMIG which models it serves, shows the profile it wants to save, and asks before saving it. After that the same words start it straight away. A saved profile keeps its model version. To move to a newer one, delete the profile and run the words again.

## Install

You need Python 3.11 or later, plus the tool you want to start (`claude` or `pi`).

```sh
ln -s "$PWD/use_model.py" ~/.local/bin/use-model
export AIDEV_SMIG_API_KEY=...   # your SMIG key
```

On macOS, `use-model` can also read the key from the Keychain item `sai-aidev-smig-api-key`.

## Words

| Word | Meaning |
| --- | --- |
| `claude`, `pi`, `codex`, `agy` | Which tool to start |
| `cheap`, `fast`, `small` | A flash, mini, haiku or similar model |
| `strong`, `best`, `big` | An opus, pro or similar model |
| anything else | Part of the model or profile name |

Claude Code only runs Claude models on SMIG. Use `pi` for the rest.

## Options

- `--default` marks the profile as your default. The picker starts on it, and new profiles use its tool.
- `--yes` saves a new profile without asking.
- `-c PATH` uses another config file. `USE_MODEL_CONFIG` does the same.
- Everything after `--` goes to the tool: `use-model opus -- --resume`.

## Profiles

Profiles live in `~/.config/use-model/config.toml`. You can write your own, which is the only way to use `codex` or `agy`:

```toml
[profiles.codex]
harness = "codex"
args = ["--search"]
```

| Key | Meaning |
| --- | --- |
| `harness` | Required: `claude`, `pi`, `codex` or `agy` |
| `model` | Passed as `--model` |
| `bin` | Program to run instead of the tool's name |
| `args` | Extra arguments |
| `env` | Extra environment variables |
| `description` | Text that words can match |
| `gateway` | `"smig"` to run through SMIG with your key |

## What it changes on your machine

- Saves profiles to its config file.
- For pi, adds a `smig-chat` provider and the chosen model to `~/.pi/agent/models.json`. Existing entries stay as they are.
- For Claude on SMIG, sets the gateway variables for that session only and ignores `ANTHROPIC_API_KEY` and `CLAUDE_CODE_OAUTH_TOKEN`.
