# Reference

## Command

`make install` provides the command as `use`, with `use-model` as a second name.

```text
use [WORDS...] [--default] [--yes] [-c CONFIG] [-- TOOL_ARGS...]
```

| Argument | Effect |
| --- | --- |
| `WORDS` | A profile name, or words describing a model |
| no `WORDS` | Opens the list of saved profiles |
| `--default` | Sets the chosen profile as `default` before starting it |
| `--yes` | Saves a new profile without asking |
| `-c CONFIG` | Uses another config file |
| `-- TOOL_ARGS` | Passed to the tool unchanged |
| `-h`, `--help` | Prints usage, when it is the first argument |

## Make targets

| Target | Effect |
| --- | --- |
| `make install` | Links `use` and `use-model` into `~/.local/bin`, or into `BIN=<folder>` |
| `make uninstall` | Removes the links that point to this checkout |
| `make test` | Runs the tests |

## Exit status

| Status | Meaning |
| --- | --- |
| the tool's own | The tool started |
| 0 | Help, the list closed, a default set from the list, or the save declined |
| 1 | Interrupted with Ctrl-C or end of input |
| 2 | Any error |

## Words

Case is ignored.

| Word | Meaning |
| --- | --- |
| `claude`, `pi`, `codex`, `agy`, `antigravity` | The tool. `antigravity` means `agy`, and `claude code` means `claude` |
| `cheap`, `fast`, `small` | Cheap tier |
| `strong`, `best`, `big` | Strong tier |
| `a`, `an`, `the`, `in`, `on`, `via`, `with`, `using`, `model`, `profile`, `harness`, `gateway`, `smig` | Ignored |
| any other word | Must appear in the model ID, profile name or description |

A model is in the cheap tier when its ID has the part `flash`, `mini`, `lite`, `nano`, `haiku` or `luna`. It is in the strong tier when it has `opus`, `pro`, `sol` or `astra`. A model with neither or both is in neither tier.

## Resolution order

1. A single word equal to a profile name starts that profile.
2. One profile matching every word starts.
3. Several matches open the list. Without a terminal, this is an error.
4. With no match, and at least one tier or other word, a new profile is built.

## Building a profile

| Step | Rule |
| --- | --- |
| Tool | From the words, else the default profile's tool if it is `claude`, `pi` or `codex`, else `claude` |
| Models considered | From `https://smig.ml.scale.com/v1/models`. For `claude`, only IDs starting `anthropic/claude-`. For `codex`, only IDs starting `openai/` |
| Fit | Every word appears in the ID, and the tier matches |
| Several families fit | The one whose name is contained in all the others, such as `gemini-flash` over `gemini-flash-lite`. Otherwise an error |
| Version | The newest |
| Route | `anthropic/`, then `bedrock/global.`, then `bedrock/us.`, then others, then `vertex` |
| Name | The model name, prefixed with the tool, with `-2`, `-3` if taken |

## Config file

The first of these that is set: `-c`, `USE_MODEL_CONFIG`, `~/.config/use-model/config.toml`. A missing file is treated as empty.

```toml
default = "claude-opus-5-6"

[profiles."claude-opus-5-6"]
harness = "claude"
gateway = "smig"
model = "anthropic/claude-opus-5-6"
```

| Key | Type | Meaning |
| --- | --- | --- |
| `harness` | string, required | `claude`, `pi`, `codex` or `agy` |
| `model` | string | Passed as `--model` |
| `bin` | string | Program to run instead of the tool's name |
| `args` | list of strings | Extra arguments, placed before `TOOL_ARGS` |
| `env` | table of strings | Extra environment variables, applied last |
| `description` | string | Text that words can match |
| `gateway` | string | `"smig"`, for `claude`, `pi` and `codex` |

## Environment variables

| Variable | Read for |
| --- | --- |
| `AIDEV_SMIG_API_KEY` | SMIG key. If unset, the Keychain item `sai-aidev-smig-api-key` is used |
| `USE_MODEL_CONFIG` | Config file path |
| `PI_CODING_AGENT_DIR` | Folder holding pi's `models.json`. Default `~/.pi/agent` |

## What a SMIG profile sets

For `claude`:

| Variable | Value |
| --- | --- |
| `ANTHROPIC_BASE_URL` | `https://smig.ml.scale.com` |
| `ANTHROPIC_AUTH_TOKEN` | Your SMIG key |
| `ANTHROPIC_MODEL` | The profile's model |
| `ANTHROPIC_DEFAULT_OPUS_MODEL`, `_SONNET_MODEL`, `_HAIKU_MODEL` | From the profile's `env` |
| `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC` | `1` |
| `CLAUDE_CODE_SKIP_MODEL_CHECK` | `1` |
| `AIDEV_SMIG_API_KEY` | Your SMIG key |
| `ANTHROPIC_API_KEY`, `CLAUDE_CODE_OAUTH_TOKEN` | Removed |

For `pi`, it sets `AIDEV_SMIG_API_KEY`, adds `--provider smig-chat`, and adds the provider and model to `models.json` if they are missing. A new model entry gets a context window of 128000 and a maximum of 16000 output tokens.

For `codex`, it sets `AIDEV_SMIG_API_KEY` and passes two `-c` settings: `model_provider=smig`, and a `smig` provider at `https://smig.ml.scale.com/v1` that uses the responses API. Your Codex config file is not changed.

## List keys

| Key | Action |
| --- | --- |
| Up, `k` | Move up |
| Down, `j` | Move down |
| Enter | Start the profile |
| `d` | Set as default without starting |
| `q`, Esc, Ctrl-C | Close |

A `*` marks the default profile.
