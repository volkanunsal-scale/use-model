<p align="center">
  <img src="docs/logo.svg" alt="" width="104" height="104">
</p>

<h1 align="center">use-model</h1>

<p align="center">Start Claude Code, pi or Codex on a SMIG model by naming it.</p>

<p align="center">
  <a href="https://github.com/volkanunsal-scale/use-model/actions/workflows/test.yml"><img alt="Tests" src="https://github.com/volkanunsal-scale/use-model/actions/workflows/test.yml/badge.svg?branch=main"></a>
  <img alt="Python 3.11 or later" src="https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white">
  <img alt="No third-party Python packages" src="https://img.shields.io/badge/dependencies-none-2ea44f">
  <img alt="macOS" src="https://img.shields.io/badge/platform-macOS-lightgrey?logo=apple">
  <img alt="Starts Claude Code, pi, Codex and agy" src="https://img.shields.io/badge/starts-Claude%20Code%20%7C%20pi%20%7C%20Codex%20%7C%20agy-6f42c1">
</p>

```sh
use opus            # Claude Code on the newest Opus
use sonnet in pi    # pi on the newest Sonnet
use sol in codex    # Codex on the newest GPT Sol
use                 # pick from your saved profiles
```

## Install

```sh
git clone https://github.com/volkanunsal-scale/use-model.git
cd use-model
make install
export AIDEV_SMIG_API_KEY=...   # your SMIG key
```

`make install` puts `use` in `~/.local/bin`, with `use-model` as a second name. `make uninstall` removes both.

## Development

`make test` runs the tests. GitHub Actions runs them on every pull request and every push to `main`, on Linux with Python 3.11.

## Documentation

| If you want to | Read |
| --- | --- |
| Try it for the first time | [Tutorial: your first model](docs/tutorial.md) |
| Get a specific task done | [How-to guides](docs/how-to.md) |
| Look up a word, option or config key | [Reference](docs/reference.md) |
| Understand why it works this way | [Explanation](docs/explanation.md) |
