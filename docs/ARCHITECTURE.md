# Architecture

## Project structure

The installable Python package is `poker`, located under `src/poker/`. The
repository is being built as a poker AI, so the structure below describes both
the modules that exist now and the ownership rules for modules added by the MVP.

```text
src/poker/
  cli/             Typer command-line boundary
  application/     Training, inference, and evaluation use cases
  core/            Poker domain types, rules, policy interfaces, and algorithms
  infrastructure/ External engines, checkpoint files, and other adapters
  config/          Configuration loading and validation
tests/
  unittests/       Fast isolated tests mirroring src/poker/
  integration/     Tests across adapters and system boundaries
```

## Layer responsibilities

| Layer | Owns | May depend on |
| --- | --- | --- |
| `cli/` | Parse terminal input, compose dependencies, call use cases, and render output | `application/`, `core/`, `infrastructure/`, `config/` |
| `application/` | Function-only use cases connecting Core methods and injected I/O ports | `core/` and injected ports |
| `core/` | Game lifecycle, players, observations, legal actions, model computation, learning state and algorithms, and port definitions | Standard library and domain-level dependencies, including PyTorch |
| `infrastructure/` | Concrete game engine, storage, external service, and file adapters | `core/` |
| `config/` | Parse and validate settings at the process boundary | Configuration libraries |

Dependencies point inward: command-line and infrastructure adapters connect to
application/core contracts; domain logic does not import CLI, application, or
infrastructure modules. ModelPlayer directly holds its PyTorch `nn.Module` in
`core/`. Application functions do not retain state in classes, globals, or closures.
GameRunner, RolloutGameObserver, SelfPlayTrainer, and PpoUpdater own domain and
learning state in Core. Application connects their methods with save/report ports.
Inject dependencies explicitly; do not introduce shared mutable game registries.
Define project-specific exceptions in `core/types/exceptions.py`.

## Game and player ownership

`core/game_runner/GameRunner` seats up to six `BasePlayer` objects and owns stable
UUID v4 player identities, UUID v4 hand IDs, initial positions, button rotation,
and hand revisions. A player ID is generated once per player; every new hand gets
a fresh hand ID. `BaseGameEngine` executes a single hand;
`infrastructure/game_engine/PokerKitGameEngine` adapts native state,
legal actions, snapshots, and payouts. Engine and behavioral player lifecycles are
separate. The first hand keeps its initial seating; later hands carry settled
stacks and rotate positions. Physical table indices differ from hand positions.
After a sit-out, two to six players continue under the dead-button rule: the big
blind advances to the next occupied seat, while the button or small blind may be
absent. Heads-up, the button posts the small blind and the big blind alternates.

BasePlayer's asynchronous `select_action` validates the request, calls the
subclass's `_select_action_impl`, and resolves bet targets in its private
`_resolve_bet_amount` method. Observations expose each player's current
`street_bet` separately from cumulative `committed` chips. Engines accept
resolved target amounts and validate legal transitions without applying player
sizing policy. Model sampling metadata retains its original action index.

`HumanPlayer` awaits an injected input port. `ModelPlayer.model` is the supplied
`nn.Module`, shared if desired by five opponents, with a separate sampling
generator per player. Its encoder is injected and shared with training.
Action selection applies a legal mask to 15 logits and preserves sampling metadata.
`GameRunner.run_hand()` drives both player kinds and owns the sequential hand
lifecycle. `play_usecase` is a thin asynchronous function that delegates to this method.
`TableState` is the shared contract for public table information and CLI
rendering. `PlayerObservation` combines it with the acting player's private hand.
`BaseGameObserver` defines notifications for applied decisions and completed
hands. Each decision notification contains the request, selected decision
including any policy trace, and applied action. Player-local records are not
public game output.

Learning uses `GameRunner.run_hand` and an observer for fresh six-player RL hands.
Terminal rewards are each player's chip profit divided by the initial big blind.

## Training ownership and remaining work

The planned `poker learn` command calls a function-only `learn_usecase`. Core
`SelfPlayTrainer` holds the learner and training counters and runs
one learner against five injected opponents; `RolloutGameObserver`
collects the learner's trajectory through the existing observer contract;
`PpoUpdater` updates the same `learner.model` parameters. The first opponents
are random, and later opponents use a distinct frozen copy from the previous
epoch. Application functions handle checkpoint I/O and reporting via injected
ports. The CLI composes training dependencies and loads checkpoints for inference and play.
`MatchEvaluator` runs independent six-player hands with a rotating roster and
summarizes the learner's chip profits. Evaluation CLI composition runs in a
separate process because PokerKit initialization consumes Python's global RNG;
its engine and player seeds are derived from the evaluation seed namespace.

For each training hand, `SelfPlayTrainer` creates a fresh 100 BB game and calls
`GameRunner.run_hand` with a `RolloutGameObserver`. The runner requests and
applies each player's decision, then notifies the observer. The observer keeps
the learner's decisions in order and attaches its terminal reward from
`HandResult`. `PpoUpdater` computes masked PPO losses over the saved decisions
using the hand's final reward as the undiscounted return. It performs multiple
optimizer steps over decision-based minibatches. `CollectionSeeds` derives distinct engine, seat, and player
seeds for training and evaluation from a root. The composition boundary distributes
these seeds when constructing the engine, players, and trainer; it must create
separate instances for evaluation. The trainer receives only its seat seed and
does not derive or validate engine seeds. The engine is reused sequentially with
fresh hand state and its own deck random stream. PokerKit state setup still
consumes global random state before the adapter replaces the deck. Checkpoints
are written at epoch boundaries and preserve collection streams, Python and
PyTorch global RNGs, model, optimizer, frozen opponent, metrics, and progress.
Model initialization is supplied by the caller; to reproduce a new run from
scratch, seed PyTorch before constructing the model. Resume restores its saved RNG.

The `poker play` CLI supports one human against five random players across hands.

The completed gameplay foundation also supports one HumanPlayer and five
ModelPlayer objects with injected input and encoder adapters. Integration tests
exercise that combination against PokerKit without an interactive terminal.

## I/O and async boundary

Terminal input and output belong to `cli/`; other external I/O belongs to
`infrastructure/` and is exposed through injected interfaces. Database, network,
and asynchronous file operations use `async def`
and are awaited by application use cases. Do not call `asyncio.run()` from an
async request path. CPU-bound PyTorch inference and training are synchronous
computation; keep them out of async I/O adapters and use an explicit worker
boundary if a future async service must invoke long-running model work.

The current MVP is a local CLI and does not need an HTTP API, database, cloud
service, or distributed worker. Add adapters only when a use case needs them.

## Tests

Unit tests mirror source paths under `tests/unittests/` and use fakes for ports.
They do not depend on LocalStack, real cloud services, or repository secrets.
Cross-boundary tests belong under `tests/integration/`. See
`docs/CONTRIBUTING.md` for local commands.

## Architecture Decision Records

| ADR | Decision |
| --- | --- |
| [ARCH-012](adrs/ARCH-012-pokerkit-game-engine.md) | Keep seating, hand lifecycle, and bet sizing in the core game contract; adapt PokerKit in infrastructure. |
| [ARCH-013](adrs/ARCH-013-game-player-and-training-ownership.md) | Keep GameRunner, players, and learning state in Core; directly hold models in ModelPlayer and expose function-only application use cases. |

## Observation encoding

`ObservationEncoder` converts a six-player `PlayerObservation` into the same
`EncodedObservation` used by inference and training. It returns a
`float32` matrix of shape `[128, 243]` and a boolean validity mask of length
128. The most recent 127 history actions are retained in chronological order,
followed by one current-decision row. Remaining rows are zero-padded at the
end. The mask is true for real rows, including the current-decision row.

Each `EncodedAction.vector` has the following fixed layout:

| Columns | Features |
| --- | --- |
| 0-51 | Own two cards as a 52-card multi-hot vector |
| 52-103 | Flop cards as a 52-card multi-hot vector |
| 104-155 | Turn card as a 52-card one-hot vector |
| 156-207 | River card as a 52-card one-hot vector |
| 208-213 | Acting position, one-hot in UTG, MP, CO, BTN, SB, BB order |
| 214-217 | Action street, one-hot in preflop, flop, turn, river order |
| 218 | Current pot |
| 219-224 | Current stacks in UTG, MP, CO, BTN, SB, BB order |
| 225-230 | Current folded flags in the same position order |
| 231-236 | Current all-in flags in the same position order |
| 237-241 | Action, one-hot in fold, check, bet, call, raise order |
| 242 | Applied action amount |

Card order is rank-major (2 through ace; clubs, diamonds, hearts, spades).
The flop is a set; turn and river retain their reveal order. Every real row
uses the current observation's visible cards, pot, stacks, and flags. History
rows identify the historical actor and street; the final decision row uses the
observer's position and current street, with action and amount set to zero.
Thus history rows are not historical state snapshots and must not be used to
predict decisions at those historical timestamps. Amounts use observation chip
units; call amounts are additional chips while bet and raise amounts are
street-total targets, matching the applied action history.

The encoder rejects missing or duplicate positions, future-street history, and
board cards beyond the current street. It never reads opponents' hidden cards.
The history validity mask differs from the 15-action legal mask applied by
`ModelPlayer`. `PokerTransformer` projects all 243 features, adds learned position
embeddings and masks padded rows in its Transformer encoder. It uses the last
valid row, the current decision, to produce `PolicyOutput`: 15 action logits
and a scalar state value. The value estimates the observing player's final net
profit in initial big blinds from the current information. History rows contain
the current snapshot and are not predictions for earlier decisions.

`ModelPlayer` masks illegal logits and records the selected index, log
probability, policy version, and state value. Training and inference use the same
observation encoder. `PokerTransformer.forward_batch` evaluates independent
decision snapshots together; historical rows are not independent examples.
Fixed evaluation and encoding fewer than six seated players remain future work. In particular,
the existing two-to-six-player interactive game cannot use this encoder after a
sit-out without a separately designed short-handed representation.
