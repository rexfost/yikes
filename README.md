# yikes

runs your code. when it blows up, it asks a free model what happened.

you know the loop: run the tests, scroll up, squint at the traceback, copy it
into a chat window, paste the file it mentions, wait. this does the boring
parts for you.

```console
$ yikes -- python examples/broken.py

Traceback (most recent call last):
  File "examples/broken.py", line 17, in <module>
    main()
  File "examples/broken.py", line 13, in main
    print("average:", average(scores))
  File "examples/broken.py", line 7, in average
    return sum(scores) / len(scores)
TypeError: unsupported operand type(s) for +: 'int' and 'str'

x exit 1 (0.06s)
asking qwen/qwen-2.5-coder-32b-instruct:free ...

╭───────────────────── probably this ──────────────────────╮
│ you're summing a dict, not a list of scores.             │
│                                                          │
│ `json.loads` gave you `{"math": 91, ...}`, and `sum()`   │
│ over a dict adds the keys, so it's trying to do          │
│ `91 + "science"` and giving up.                          │
│                                                          │
│ you want the values:                                     │
│                                                          │
│ ```python                                                │
│ scores = json.loads(raw).values()                        │
│ ```                                                      │
╰──────────────────────────────────────────────────────────╯
```

(it's a wrapper, not magic. but it's a good wrapper.)

## install

```console
pip install -e .
```

or if you don't want to think about venvs:

```console
pipx install git+https://github.com/rexfost/yikes
```

on windows there's also a chunky `yikes-gui.exe` on the
[releases page](https://github.com/rexfost/yikes/releases). it's
self contained, no python install needed. windows will grumble about an
unsigned exe, because it is one.

## the free model part

out of the box it talks to [openrouter](https://openrouter.ai), which has
models that cost actual zero dollars. you need a key, but the key is free:

1. grab one at <https://openrouter.ai/keys>
2. `export YIKES_API_KEY=sk-or-...`

the default model has `:free` in the name. free models get rate limited and
they come and go, so if one starts 404ing or complaining, pick another from
<https://openrouter.ai/models?max_price=0> and set `YIKES_MODEL`.

it speaks plain openai chat completions, so you can also point
`YIKES_BASE_URL` at groq, together, a local llama server, whatever. no code
changes needed.

## usage

```console
yikes -- pytest -q
yikes -- python app.py
yikes -- npm test
```

if it exits clean, you get the output and an `ok exit 0`, and nobody gets
asked anything.

some flags that earned their keep:

| flag | what it does |
| --- | --- |
| `--no-ai` | just run the thing. good for ci, or when you're offline |
| `-e, --explain FILE` | don't run anything, just explain a log (`-` reads stdin) |
| `--json` | one json blob, for scripts |
| `-q, --quiet` | skip the command output, just the diagnosis |
| `--timeout 30` | kill the command after 30s instead of 120 |
| `--model X` | override the model for this run |
| `--gui` | open the window instead of arguing with flags |

the exit code is always the command's own exit code, so you can drop `yikes`
in front of something in a script and nothing downstream cares.

piping a log in is honestly the feature i use most:

```console
$ npm test 2>&1 | yikes -e -
```

## there's a window now

`yikes --gui` (or the exe) opens a small app: one tab for running a
command, one for writing or opening code. output on top, the model's
verdict at the bottom, key and model boxes in the corner because
nobody wants to set environment variables before clicking a button.

the exe can't be its own python, so the code tab uses whatever python
it finds on your PATH. no python? command mode still works fine, and
"ask the ai" will still review whatever's in the editor.

## builds and releases

this repo is set up for exactly **one** weekly build. sunday at 04:00 utc,
actions builds `yikes-gui.exe` and publishes it as a prerelease tagged
`weekly-YYYY-MM-DD`. before it builds, a little gate job checks whether a
`weekly-*` release already exists — once there is one, later sundays just
exit. so you get a single exe, not a wall of releases.

want a numbered release later? bump the version like a normal person, commit,
then tag it:

```console
$ git tag -a v0.4.1 -m "v0.4.1"
$ git push --follow-tags
```

a normal release appears with the exe attached. you can also trigger the
weekly build early from actions → build → run workflow.

## config

| env var | default | |
| --- | --- | --- |
| `YIKES_API_KEY` | — | required, unless `--no-ai` |
| `OPENROUTER_API_KEY` | — | also works, if it's already set |
| `YIKES_MODEL` | `qwen/qwen-2.5-coder-32b-instruct:free` | any openai-ish model id |
| `YIKES_BASE_URL` | `https://openrouter.ai/api/v1` | for other providers |
| `YIKES_TIMEOUT` | `90` | seconds to wait for the model |

there's no dotenv loading on purpose. `.env` files are how keys end up in
commits.

## what actually gets sent

the command, its exit code, its output (trimmed to ~9k characters, head and
tail), and up to four short snippets from files the error points at. that's
it. no repo upload, no telemetry, and it doesn't go snooping through files
the error didn't mention.

still, use your head. free endpoints are usually rate limited *and* logged,
so don't pipe company secrets through one. `--no-ai` exists for a reason.

## tests

```console
pip install -e ".[dev]"
pytest -q
```

## license

mit. go nuts.
