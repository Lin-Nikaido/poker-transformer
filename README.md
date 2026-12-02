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

## Training and inference

```powershell
uv run poker learn --checkpoint model.pt --seed 7 --rollout-size 2 --batch-size 1 --epoch 1
uv run poker learn --checkpoint model.pt --resume --epochs 1
uv run poker infer --checkpoint model.pt --request decision.json --seed 7
uv run poker evaluate --checkpoint model.pt --hands 600 --seed 7
uv run poker evaluate --checkpoint model.pt --opponent previous.pt --hands 600 --seed 7
uv run poker play --checkpoint model.pt
```

`learn` saves after each completed epoch and refuses to overwrite an existing
checkpoint unless resumed. On resume, the saved seed, PPO configuration and
episode count and minibatch size are restored. `--epoch` counts additional
collection-and-update rounds. `--rollout-size` sets the hands collected per round,
and `--batch-size` sets the maximum decisions per optimizer step. A new run uses
each collected decision once per round. Without `--batch-size`, each update uses all
decisions. `--epochs` and `--episodes` remain aliases for `--epoch` and
`--rollout-size`, respectively. Large batches can require substantial memory. `infer` reads a
JSON `DecisionRequest` and writes a JSON `PlayerDecision`; observations must
contain six players. `evaluate` runs fresh six-player 100 BB hands against five
fixed weighted random players, or five frozen players loaded from `--opponent`.
The JSON result reports the seed, hands, total and mean chip profit, seat counts,
standard error and normal-approximation 95% confidence interval. One chip is one
big blind. The interval is unavailable for one hand and can be unreliable with
few hands or skewed results; repeat evaluations with independent seeds. Evaluation
runs in a separate process so PokerKit's global random use cannot change the
training process. It does not update either model or the checkpoints.
