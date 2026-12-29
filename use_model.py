#!/usr/bin/env python3
import http.client
import json
import os
import re
import subprocess
import sys
import tempfile
import tomllib
from dataclasses import dataclass

HARNESSES = ("claude", "pi", "codex", "agy")
SMIG = "https://smig.ml.scale.com"
KEY_VAR = "AIDEV_SMIG_API_KEY"
PI_PROVIDER = "smig-chat"
KEYCHAIN_ITEM = "sai-aidev-smig-api-key"
CODEX_PROVIDER = f'model_providers.smig={{name="SMIG",base_url="{SMIG}/v1",env_key="{KEY_VAR}",wire_api="responses"}}'
USAGE = """usage: use [WORDS...] [--default] [--yes] [-c CONFIG] [-- TOOL_ARGS...]

  use opus            start Claude on the newest Opus on SMIG
  use sonnet in pi    start pi on the newest Sonnet on SMIG
  use sol in codex    start Codex on the newest GPT Sol on SMIG
  use                       pick from your saved profiles

  --default  also make the chosen profile the default
  --yes      save a new profile without asking
"""
FILLER = frozenset("a an the in on via with using model profile harness gateway smig".split())
TIERS = {"cheap": "cheap", "fast": "cheap", "small": "cheap", "strong": "strong", "best": "strong", "big": "strong"}
CHEAP_PARTS = frozenset("flash mini lite nano haiku luna".split())
STRONG_PARTS = frozenset("opus pro sol astra".split())
SEPARATORS = re.compile(r"[/\-._:]")
VERSION = re.compile(r"v?[0-9]+(?:p[0-9]+)?[a-z]?")
REGIONS = frozenset("global us eu apac jp au ca".split())


class Error(Exception):
    pass


@dataclass(frozen=True)
class Query:
    harness: str | None
    tier: str | None
    terms: tuple[str, ...]


def parse_words(words: list[str]) -> Query:
    harness = tier = None
    terms = []
    for word in re.sub(r"\bclaude[ -]code\b", "claude", " ".join(words).lower()).split():
        if word in FILLER:
            continue
        if word in HARNESSES or word == "antigravity":
            value = "agy" if word == "antigravity" else word
            if harness not in (None, value):
                raise Error(f"two harnesses: {harness} and {value}")
            harness = value
        elif word in TIERS:
            if tier not in (None, TIERS[word]):
                raise Error(f"two tiers: {tier} and {TIERS[word]}")
            tier = TIERS[word]
        else:
            terms.append(word)
    return Query(harness, tier, tuple(terms))


def tier_of(model: str) -> str:
    parts = set(SEPARATORS.split(model.lower()))
    cheap, strong = bool(parts & CHEAP_PARTS), bool(parts & STRONG_PARTS)
    if cheap == strong:
        return "mid"
    return "cheap" if cheap else "strong"


def match(profiles: dict, query: Query) -> list[str]:
    found = []
    for name, profile in profiles.items():
        model = profile.get("model", "")
        if query.harness not in (None, profile["harness"]):
            continue
        if query.tier and (not model or tier_of(model) != query.tier):
            continue
        fields = (model.lower(), name.lower(), profile.get("description", "").lower())
        if all(any(term in field for field in fields) for term in query.terms):
            found.append(name)
    return found


def model_key(model: str) -> str:
    parts = model.split("/")
    key = parts[-1].lower()
    if parts[0] != "bedrock":
        return key
    head, dot, rest = key.partition(".")
    if dot and head in REGIONS:
        key = rest
    head, dot, rest = key.partition(".")
    return rest if dot and head.isalpha() else key


def family_of(model: str) -> str:
    parts = SEPARATORS.split(model_key(model))
    return "-".join(p for p in parts if p not in ("preview", "latest") and not VERSION.fullmatch(p))


def route_rank(model: str) -> int:
    for rank, prefix in enumerate(("anthropic/", "bedrock/global.", "bedrock/us.")):
        if model.startswith(prefix):
            return rank
    return 4 if model.startswith("vertex") else 3


def version_order(key: str) -> list[tuple]:
    return [(0, int(run), "") if run.isdigit() else (1, 0, run) for run in re.findall(r"[0-9]+|[^0-9]+", key)]


def choose_model(ids: list[str], query: Query) -> str:
    fits = [
        m for m in ids
        if all(term in m.lower() for term in query.terms) and query.tier in (None, tier_of(m))
    ]
    if not fits:
        raise Error("no model on SMIG fits those words")
    families = sorted({family_of(m) for m in fits})
    if len(families) > 1:
        parts = {f: set(f.split("-")) for f in families}
        plain = [f for f in families if all(parts[f] <= other for other in parts.values())]
        if not plain:
            raise Error(f"several models fit ({', '.join(families[:8])}); add a word")
        fits = [m for m in fits if family_of(m) == plain[0]]
    newest = max((model_key(m) for m in fits), key=version_order)
    return min((m for m in fits if model_key(m) == newest), key=route_rank)


def build_profile(query: Query, ids: list[str], profiles: dict, default_harness: str | None) -> tuple[str, dict]:
    harness = query.harness or (default_harness if default_harness in ("claude", "pi", "codex") else "claude")
    if harness == "agy":
        raise Error(f"{harness} has no SMIG route; write a profile for it in the config")
    profile = {"harness": harness, "gateway": "smig"}
    if harness == "claude":
        claude_ids = [m for m in ids if m.startswith("anthropic/claude-")]
        try:
            model = choose_model(claude_ids, query)
        except Error as error:
            raise Error(f"{error}\nclaude only runs Claude models on SMIG; add `pi` for others") from None
        profile["model"] = model
        profile["env"] = {}
        for alias, term in (("OPUS", "opus"), ("SONNET", "sonnet"), ("HAIKU", "sonnet")):
            try:
                pinned = choose_model(claude_ids, Query(None, None, (term,)))
            except Error:
                pinned = model
            profile["env"][f"ANTHROPIC_DEFAULT_{alias}_MODEL"] = pinned
    elif harness == "codex":
        try:
            model = choose_model([m for m in ids if m.startswith("openai/")], query)
        except Error as error:
            raise Error(f"{error}\ncodex only runs OpenAI models on SMIG; add `pi` or `claude` for others") from None
        profile["model"] = model
    else:
        model = choose_model(ids, query)
        profile["model"] = f"{PI_PROVIDER}/{model}"
    profile["description"] = "built by use-model"
    key = model_key(model)
    name = base = key if key.startswith(f"{harness}-") else f"{harness}-{key}"
    number = 1
    while name in profiles:
        number += 1
        name = f"{base}-{number}"
    return name, profile


def launch_plan(profile: dict, environ: dict, read_key, extra: list[str]) -> tuple[list[str], dict]:
    harness, model = profile["harness"], profile.get("model")
    argv = [os.path.expanduser(profile.get("bin") or harness)]
    env = dict(environ)
    if model:
        argv += ["--model", model]
    if profile.get("gateway") == "smig":
        key = read_key()
        env[KEY_VAR] = key
        if harness == "pi":
            argv += ["--provider", PI_PROVIDER]
        elif harness == "codex":
            argv += ["-c", "model_provider=smig", "-c", CODEX_PROVIDER]
        else:
            env.pop("ANTHROPIC_API_KEY", None)
            env.pop("CLAUDE_CODE_OAUTH_TOKEN", None)
            env.update(
                ANTHROPIC_BASE_URL=SMIG,
                ANTHROPIC_AUTH_TOKEN=key,
                CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1",
                CLAUDE_CODE_SKIP_MODEL_CHECK="1",
            )
            if model:
                env["ANTHROPIC_MODEL"] = model
    env.update(profile.get("env", {}))
    return argv + profile.get("args", []) + extra, env


def write(path: str, text: str) -> None:
    real = os.path.realpath(path)
    os.makedirs(os.path.dirname(real), exist_ok=True)
    mode = os.stat(real).st_mode & 0o777 if os.path.exists(real) else 0o600
    handle, temporary = tempfile.mkstemp(dir=os.path.dirname(real))
    with os.fdopen(handle, "w", encoding="utf-8") as f:
        f.write(text)
    os.chmod(temporary, mode)
    os.replace(temporary, real)


def read(path: str) -> str:
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return ""
    except (OSError, UnicodeError) as error:
        raise Error(f"cannot read {path}: {error}") from None


def parse(path: str, text: str) -> dict:
    try:
        return tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise Error(f"{path} is not valid TOML: {error}") from None


def load(path: str) -> dict:
    cfg = parse(path, read(path))
    profiles = cfg.get("profiles", {})
    if not isinstance(profiles, dict):
        raise Error(f"{path}: profiles must be a table")
    for name, profile in profiles.items():
        valid = (
            isinstance(profile, dict)
            and profile.get("harness") in HARNESSES
            and all(isinstance(profile.get(k, ""), str) for k in ("model", "bin", "description"))
            and isinstance(profile.get("args", []), list)
            and all(isinstance(a, str) for a in profile.get("args", []))
            and isinstance(profile.get("env", {}), dict)
            and all(isinstance(v, str) for v in profile.get("env", {}).values())
            and (profile.get("gateway") is None
                 or profile["gateway"] == "smig" and profile["harness"] in ("claude", "pi", "codex"))
        )
        if not valid:
            raise Error(f"{path}: profile {name!r} is invalid; see the README for the keys")
    return cfg


def toml(value) -> str:
    if isinstance(value, dict):
        return "{ " + ", ".join(f"{toml(k)} = {toml(v)}" for k, v in value.items()) + " }"
    if isinstance(value, list):
        return "[" + ", ".join(toml(v) for v in value) + "]"
    return json.dumps(value, ensure_ascii=False)


def save_profile(path: str, name: str, profile: dict) -> None:
    lines = [f"[profiles.{toml(name)}]"] + [f"{k} = {toml(v)}" for k, v in profile.items()]
    old = read(path)
    text = (old.rstrip("\n") + "\n\n" if old.strip() else "") + "\n".join(lines) + "\n"
    parse(path, text)
    write(path, text)


def set_default(path: str, name: str) -> None:
    old = read(path)
    head, bracket, tail = re.split(r"(?m)^(\[)", old, maxsplit=1) if re.search(r"(?m)^\[", old) else (old, "", "")
    head = re.sub(r"(?m)^default[ \t]*=.*\n?", "", head)
    text = f"default = {toml(name)}\n" + head + bracket + tail
    before, after = parse(path, old), parse(path, text)
    if after != {**before, "default": name}:
        raise Error(f"cannot set default in {path} safely; edit it by hand")
    write(path, text)


def add_pi_model(path: str, model: str) -> None:
    try:
        data = json.loads(read(path) or "{}")
        provider = data.setdefault("providers", {}).setdefault(PI_PROVIDER, {
            "name": "SMIG",
            "baseUrl": f"{SMIG}/v1",
            "api": "openai-completions",
            "apiKey": f"${KEY_VAR}",
            "authHeader": True,
            "compat": {"supportsStore": False},
        })
        if provider.get("baseUrl") != f"{SMIG}/v1":
            raise Error(f"{path}: provider {PI_PROVIDER} points somewhere else than SMIG")
        models = provider.setdefault("models", [])
        if any(m.get("id") == model for m in models):
            return
        models.append({"id": model, "name": model, "contextWindow": 128000, "maxTokens": 16000})
    except (ValueError, AttributeError, TypeError):
        raise Error(f"{path} is not a pi models file; fix it first") from None
    write(path, json.dumps(data, indent=2) + "\n")


def smig_key() -> str:
    key = os.environ.get(KEY_VAR, "")
    if not key:
        try:
            found = subprocess.run(
                ["security", "find-generic-password", "-s", KEYCHAIN_ITEM, "-w"],
                capture_output=True, text=True, timeout=10,
            )
            key = found.stdout.strip() if found.returncode == 0 else ""
        except (OSError, subprocess.SubprocessError):
            key = ""
    if not re.fullmatch(r"[\x21-\x7e]+", key):
        raise Error(f"no SMIG key: set {KEY_VAR}")
    return key


def fetch_models(key: str) -> list[str]:
    connection = http.client.HTTPSConnection(SMIG.removeprefix("https://"), timeout=10)
    try:
        connection.request("GET", "/v1/models", headers={
            "Authorization": f"Bearer {key}", "User-Agent": "use-model/1",
        })
        response = connection.getresponse()
        if response.status != 200:
            raise Error(f"SMIG answered HTTP {response.status} for the model list")
        data = json.loads(response.read(8_000_000))["data"]
        return [m["id"] for m in data if re.fullmatch(r"[\x21-\x7e]+", m["id"])]
    except (OSError, ValueError, KeyError, TypeError, http.client.HTTPException) as error:
        raise Error(f"cannot list SMIG models ({type(error).__name__})") from None
    finally:
        connection.close()


def pick(profiles: dict, names: list[str], default: str | None) -> tuple[str | None, str]:
    import curses

    def loop(screen):
        curses.curs_set(0)
        curses.use_default_colors()
        selected = names.index(default) if default in names else 0
        width = max(len(n) for n in names)
        while True:
            height, columns = screen.getmaxyx()
            rows = max(1, height - 2)
            top = max(0, selected - rows + 1)
            screen.erase()
            for y, name in enumerate(names[top:top + rows]):
                profile = profiles[name]
                line = (f"{'*' if name == default else ' '} {name:<{width}}  "
                        f"{profile['harness']:<6}  {profile.get('model', '-')}")
                screen.addnstr(y, 0, line, columns - 1,
                               curses.A_REVERSE if top + y == selected else curses.A_NORMAL)
            if height > 1:
                screen.addnstr(height - 1, 0, "up/down move, enter launch, d set default, q quit", columns - 1)
            key = screen.getch()
            if key in (curses.KEY_UP, ord("k")):
                selected = max(0, selected - 1)
            elif key in (curses.KEY_DOWN, ord("j")):
                selected = min(len(names) - 1, selected + 1)
            elif key in (10, 13, curses.KEY_ENTER):
                return "launch", names[selected]
            elif key == ord("d"):
                return "default", names[selected]
            elif key in (ord("q"), 27):
                return None, names[selected]

    os.environ.setdefault("ESCDELAY", "25")
    try:
        return curses.wrapper(loop)
    except KeyboardInterrupt:
        return None, ""


def exec_tool(argv: list[str], env: dict) -> None:
    sys.stdout.flush()
    try:
        os.execvpe(argv[0], argv, env)
    except OSError as error:
        raise Error(f"cannot start {argv[0]}: {error.strerror}") from None


def arguments(argv: list[str]) -> tuple[list[str], list[str], dict]:
    extra = []
    if "--" in argv:
        cut = argv.index("--")
        argv, extra = argv[:cut], argv[cut + 1:]
    words, options = [], {"default": False, "yes": False, "config": None}
    rest = iter(argv)
    for arg in rest:
        if arg in ("--default", "--yes"):
            options[arg[2:]] = True
        elif arg == "-c":
            options["config"] = next(rest, None)
            if not options["config"]:
                raise Error("-c needs a path")
        elif arg.startswith("-"):
            raise Error(f"unknown flag {arg}; arguments for the tool go after --")
        else:
            words.append(arg)
    return words, extra, options


def create(words: list[str], cfg: dict, path: str, yes: bool) -> str | None:
    query = parse_words(words)
    if not (query.terms or query.tier):
        raise Error("no saved profile matches; name a model, such as `use opus`")
    profiles = cfg.get("profiles", {})
    default = profiles.get(cfg.get("default"), {}).get("harness")
    name, profile = build_profile(query, fetch_models(smig_key()), profiles, default)
    print(f"new profile {name}: {profile['harness']} on {profile['model']}")
    if not yes:
        if not (sys.stdin.isatty() and sys.stdout.isatty()):
            raise Error("not a terminal: pass --yes to save this profile")
        if input("Save and launch? [y/N] ").strip().lower() not in ("y", "yes"):
            return None
    save_profile(path, name, profile)
    return name


def select(words: list[str], cfg: dict, path: str, yes: bool) -> tuple[str | None, str | None]:
    profiles = cfg.get("profiles", {})
    interactive = sys.stdin.isatty() and sys.stdout.isatty()
    if not words:
        if not (profiles and interactive):
            raise Error("nothing to pick from; try `use opus`" if interactive else USAGE)
        return pick(profiles, list(profiles), cfg.get("default"))
    if len(words) == 1 and words[0] in profiles:
        return "launch", words[0]
    matched = match(profiles, parse_words(words))
    if len(matched) == 1:
        return "launch", matched[0]
    if matched:
        if not interactive:
            raise Error("several profiles match: " + ", ".join(matched))
        return pick(profiles, matched, cfg.get("default"))
    name = create(words, cfg, path, yes)
    return ("launch", name) if name else (None, None)


def run(argv: list[str]) -> int:
    if argv[:1] in (["-h"], ["--help"]):
        print(USAGE, end="")
        return 0
    words, extra, options = arguments(argv)
    path = os.path.expanduser(
        options["config"] or os.environ.get("USE_MODEL_CONFIG") or "~/.config/use-model/config.toml")
    action, name = select(words, load(path), path, options["yes"])
    if action is None:
        return 0
    if action == "default" or options["default"]:
        set_default(path, name)
        print(f"default: {name}")
    if action == "default":
        return 0
    profile = load(path)["profiles"][name]
    command, env = launch_plan(profile, os.environ, smig_key, extra)
    if profile.get("gateway") == "smig" and profile["harness"] == "pi":
        folder = os.path.expanduser(env.get("PI_CODING_AGENT_DIR") or "~/.pi/agent")
        add_pi_model(os.path.join(folder, "models.json"), profile["model"].removeprefix(f"{PI_PROVIDER}/"))
    exec_tool(command, env)
    return 0


def main(argv: list[str]) -> int:
    try:
        return run(argv)
    except Error as error:
        print(f"use-model: {error}", file=sys.stderr)
        return 2
    except (KeyboardInterrupt, EOFError):
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
