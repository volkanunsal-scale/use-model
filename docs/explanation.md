# Explanation

## Why words become saved profiles

Naming a model is quick to type, but it is ambiguous over time. `opus` can mean a different model next month. Saving the result as a profile fixes the version you chose, and later starts need no model list from SMIG. The cost is that you move to a newer model on purpose, by deleting the profile.

The save question exists because the words are a guess. Seeing the model ID before it is written lets you catch a wrong one.

## Why Claude Code only gets Claude models

Claude Code talks to the Anthropic messages API. When this was built, SMIG served that API only for IDs starting `anthropic/claude-`, and returned an error for the same models under `bedrock/`. pi talks to the chat completions API, which covers the rest of the list.

## Why Codex only gets OpenAI models

Codex talks to the OpenAI responses API. When this was built, SMIG answered it for OpenAI models, and returned an error for Claude, Gemini and Nemotron models.

## Why the tool sets the gateway itself

The other common approach is a wrapper script per gateway that sets the variables and runs Claude Code. Such scripts grow personal dependencies and are hard to share. Setting the variables inside `use-model` means a new person needs only a key.

The variables apply to the started process only. Your shell and your Claude Code settings keep their values.

## Why three background models are pinned

Claude Code picks models by the aliases Opus, Sonnet and Haiku for some of its own work. On SMIG those aliases need full IDs. The profile records them when it is built, so that work does not fail on a model name SMIG does not know. Haiku is pinned to a Sonnet model.

## Why the key is never saved

The config file is something you might copy to a colleague. The key comes from your environment or Keychain at each start, so the file holds no secret.

## What it leaves out

`use-model` only starts a tool. It does not resume or move sessions, start anything on another machine, or manage more than one gateway. Each of those would add setup for the person you share it with.
