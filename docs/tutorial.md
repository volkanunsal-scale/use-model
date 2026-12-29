# Tutorial: your first model

In this lesson we install `use-model`, start Claude Code on an Opus model, and then start it again from the saved profile. It takes a few minutes.

## Before we start

We need:

- A Mac with Python 3.11 or later
- Claude Code installed, so that `claude --version` prints a version
- A SMIG API key

## Step 1: Install

```sh
git clone https://github.com/volkanunsal-scale/use-model.git
cd use-model
make install
use --help
```

The last command prints a few lines starting with `usage: use`. If the shell says `command not found`, add `~/.local/bin` to your `PATH` and open a new terminal.

## Step 2: Give it your key

```sh
export AIDEV_SMIG_API_KEY=your-key-here
```

## Step 3: Ask for Opus

```sh
use opus
```

`use` asks SMIG for its model list and shows what it found. The version number depends on what SMIG serves that day:

```text
new profile claude-opus-5-6: claude on anthropic/claude-opus-5-6
Save and launch? [y/N]
```

Type `y` and press Enter. Claude Code starts.

If you are signed in to claude.ai, Claude Code says that claude.ai connectors are disabled. That is expected, because this session uses your SMIG key.

## Step 4: Check that it answers

At the Claude Code prompt, type:

```text
Reply with only the word ok
```

Claude replies `ok`. Now type `/exit` to leave.

## Step 5: Start it again

```sh
use opus
```

This time there is no question. Claude Code starts straight away, because `use` saved a profile in step 3.

## Step 6: See your profile

```sh
use
```

A list appears with one row, your new profile. Press `q` to close it.

We installed the tool, started a model by naming it, and saved a profile. Next, try the [how-to guides](how-to.md).
