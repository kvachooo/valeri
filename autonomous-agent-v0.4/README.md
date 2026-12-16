# Autonomous Agent Runtime v0.4

A local persistent job queue and worker prototype.

## Run
Python 3.10+, standard library only.

```bash
python runtime.py add "calculate: 125*1.18"
python runtime.py worker
```

The worker remains active and polls the SQLite queue every two seconds.
In another terminal:

```bash
python runtime.py add "note: first milestone"
python runtime.py list
```

For a one-job test: `python runtime.py worker --once`.

## Supported tasks
- `calculate: 12*7` or `გამოთვალე: 12*7`
- `note: save this text`
- `list notes`

## Safety and limitations
Only a small allowlisted local command grammar is executable. No shell commands,
arbitrary Python execution, unrestricted network access, or external side effects.
Unsupported tasks fail closed. This version provides persistent runtime plumbing;
it does not yet include an LLM planner or general autonomous reasoning.

## Tests
```bash
python -m unittest -v
```
