# How-to guides

## Start a model in pi

```sh
use sonnet in pi
```

## Start an OpenAI model in Codex

```sh
use sol in codex
```

Codex shows a warning that it is "Running without the shared background server". This is expected, because `use` passes the SMIG settings as `-c` options.

## Pass arguments to the tool

Put them after `--`:

```sh
use opus -- --resume
use opus -- -p "Summarize this repository"
```

## Resume a session

When Claude Code exits, it prints a `claude --resume` command. That command starts Claude Code without SMIG. Resume through `use` instead, with the same session ID:

```sh
use opus -- --resume <session-id>
```

## Skip the save question

Use `--yes`, which you need in a script or anywhere without a terminal:

```sh
use opus --yes -- -p "Reply with only the word ok"
```

## Set a default profile

```sh
use opus --default
```

To do it from the list, run `use`, move to a profile and press `d`.

## Write your own profile

Do this for agy, or for Codex without SMIG. Add it to `~/.config/use-model/config.toml`:

```toml
[profiles.codex]
harness = "codex"
args = ["--search"]
```

Then start it by name:

```sh
use codex
```

## Move to a newer model

1. Open `~/.config/use-model/config.toml`.
2. Delete the profile's `[profiles."..."]` table.
3. If a `default` line names that profile, delete the line.
4. Run the same words again, for example `use opus`.

## Use a second config file

```sh
use -c ~/work/models.toml opus
```

To make it permanent for a shell, set `USE_MODEL_CONFIG`.

## Run the tests

From the repository folder:

```sh
make test
```

The tests need no SMIG key and send nothing to SMIG.

## Fix "no SMIG key"

Set `AIDEV_SMIG_API_KEY`, or store the key in the macOS Keychain:

```sh
security add-generic-password -s sai-aidev-smig-api-key -a "$USER" -w
```

The command asks for the key, so it stays out of your shell history.

## Fix "several models fit"

The message lists the families that matched. Add a word that only one of them has, for example `use opus` instead of `use claude`.

## Fix "claude only runs Claude models on SMIG"

Add `pi` to the words:

```sh
use nemotron super in pi
```

## Fix "provider smig-chat points somewhere else than SMIG"

Open `~/.pi/agent/models.json` and rename or remove your own `smig-chat` provider. `use-model` needs that name for SMIG.
