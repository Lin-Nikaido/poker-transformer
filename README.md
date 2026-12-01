# Poker Transformer AI

A PyTorch Transformer poker agent trained with reinforcement learning through
self-play. The MVP targets six-max no-limit Texas Hold'em and provides a
reproducible local workflow for training, inference, and match evaluation.

## Development

Requirements: Python 3.12 and `uv`.

```powershell
uv sync --extra dev
uv run poker --help
```

See [INSTRUCTION.md](INSTRUCTION.md) for the agreed MVP requirements and
implementation roadmap, [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for layer
ownership, and [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md) for development
checks.

## Play a session

```powershell
uv run poker play
```

Play against five random players. To play against an untrained model, run
`uv run poker play --model`. Model play requires six seated players and ends
if a player sits out. Hands continue automatically. Enter `q` at
the action prompt or press Ctrl+C to quit. When a player has no chips, enter a
buy-in amount or press Enter to end the session. Enter `f` to fold, `x` to check,
`c` to call, or `b` / `r` followed by a pot fraction to bet / raise, for
example `r 0.5`. The available fractions are `0.2`, `0.5`, `0.8`, `1.0`,
`1.5`, and `2.0`. The displayed action list depends on the current game state.
