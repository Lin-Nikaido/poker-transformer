---
id: ARCH-013
title: Core GameRunner and Player Ownership with Function-only Use Cases
domain: architecture
status: active
date: 2026-12-02
rules: true
files:
  - 'src/poker/**/*.py'
---

## Context

The previous engine adapter owned seating, player-state copies, button rotation,
and hand execution together. There was no behavioral player contract. The agreed
application design requires state to remain outside application objects and
requires ModelPlayer to hold a PyTorch nn.Module directly.

## Decision

Core GameRunner owns a roster of up to six players, stable UUID v4 player identities, UUID v4
hand IDs, hand revisions, position rotation, and consecutive-hand lifecycle. Each
BasePlayer receives one ID at construction, and GameRunner creates a fresh hand ID
when each hand starts. BaseGameEngine defines the single-hand execution contract;
PokerKitGameEngine implements it in infrastructure.
The engine owns native cards, stacks, legal transitions, and payouts. GameRunner reads
snapshots through that contract rather than duplicating native rules.

Learning uses GameRunner.run_hand and BaseGameObserver for each one-hand episode.
Terminal rewards are computed from the existing HandResult by dividing each
player's net chip profit by the initial big blind. Intermediate rewards are zero.

BasePlayer owns asynchronous `select_action`: validate the player identity, await
the subclass's `_select_action_impl`, and resolve betting targets through the private
`_resolve_bet_amount` method. Subclasses implement `_select_action_impl` and inherit
this common path. Returned actions contain explicit target amounts; model
sampling metadata retains the original discrete action index and probability.
HumanPlayer uses an injected
BaseActionSource; ModelPlayer directly holds the supplied nn.Module, an observation
encoder, and its own sampling generator. It never owns an optimizer. Multiple
ModelPlayer instances may share a module while keeping identities and sampling
state separate. Module mode and updates are managed by the caller, not by each turn.

```python
from uuid import uuid4

player = ModelPlayer(
    player_id=uuid4(),
    model=model,
    encoder=encoder,
    seed=42,
)
game_runner.seat_player(player=player, table_seat=0)
```

Application contains use-case functions only. Inject Core objects and I/O ports
through keyword arguments. Do not retain state in application classes, global
variables, or closures. Function-local references to returned progress are allowed.
GameRunner.run_hand is the common sequential execution method used by play_usecase
and rollout collection. The GameRunner that owns the roster and hand
lifecycle also drives each seated player's action selection.

```python
async def play_usecase(*, game_runner: GameRunner) -> HandResult:
    return await game_runner.run_hand()
```

Core SelfPlayTrainer holds the learner, injected opponents and seeded engine,
and collection counters, and runs fresh 100 BB hands through GameRunner.
RolloutGameObserver implements BaseGameObserver and collects learner-local
trajectories. Core PPOUpdater holds optimizer state and updates the same
learner.model instance. Application learning functions coordinate collection,
updates, frozen opponents, and an injected checkpoint port. Checkpoints are taken
at completed epoch boundaries and include model and optimizer state, the frozen
opponent, progress, configuration, metrics, and random stream states. The
infrastructure adapter persists these asynchronously. The initial opponents are
random; subsequent opponents share an independent frozen copy of the previous
epoch's learner.

## Implementation Boundary

The initial hand preserves explicitly assigned positions. Subsequent hands rotate
positions and carry settled stacks by PlayerId. Table seats are physical indices;
Seat represents UTG/MP/CO/BTN/SB/BB positions. Between hands, GameRunner accepts
buy-ins and sit-outs by player identity. After a sit-out, the big blind advances
to the next occupied physical seat; the previous big blind's physical seat
becomes the small blind position, and the previous small blind position becomes
the button. Either position may be empty. Heads-up, the button is the small blind
and the big blind alternates. The CLI asks for a buy-in, sit-out, or exit for
each player without chips, and ends when fewer than two players remain. Learning will create fresh
100 BB hands rather than making
automatic replenishment a universal GameRunner rule.

The ModelPlayer adapter expects a PolicyOutput with 15 logits and a scalar state
value. The logits represent fold, check, call, six bets, and six raises. The
injected encoder remains a port. Selection returns the original action index,
log probability, policy version, and state value. Sizes are
resolved by BasePlayer using public street bets, the pot, remaining stack, and
legal target bounds. The engine executes the resolved action and records applied
amounts without imposing sizing policy.

## Rationale

**Alternative: application service objects**
They place game and learning state in the layer the user explicitly requires to
remain function-only.

**Alternative: a standalone Core run_hand function**
It makes the hand-lifecycle owner an implicit argument to a function. Keeping
execution on GameRunner makes the roster, current hand, and player action loop one
cohesive domain capability. GameRunner only coordinates player decisions; rollout
collection and PPO optimization remain separate learning responsibilities.

**Alternative: a mandatory Policy object between Player and Module**
It adds an ownership indirection that is unnecessary for the approved design.
ModelPlayer performs the inference adaptation around its directly held module.

## Consequences

- Positive: human and model players share one game and engine contract.
- Positive: native rules remain in PokerKit; unit tests can inject isolated engines.
- Positive: shared weights do not imply shared identity or sampling generators.
- Negative: BasePokerGame/PokerKitGame callers must migrate to GameRunner/BaseGameEngine/
  PokerKitGameEngine. This is an intentional internal API change before release.
- Negative: learning must preserve the inference action order and add the PPO
  value/trajectory contract explicitly in later steps.

## Compliance

**Do:**

- Keep GameRunner, players, and stateful learning components in Core.
- Use function-only application entry points and inject dependencies.
- Keep PokerKit imports in infrastructure and PyTorch computation in Core.
- Pass only player-local observation snapshots to Player implementations.
- Attribute results and trajectories to stable player identities.
- Keep a frozen opponent's weights independent from the updated learner's weights.
- Restore every collection random stream and the global Python and PyTorch RNGs
  when resuming an epoch-boundary checkpoint.

**Don't:**

- Define application-layer classes or mutable module-level state.
- Require ModelPlayer to obtain its model through a Policy wrapper.
- Duplicate stacks or private cards inside behavioral Player objects.
- Mutate shared model mode or weights during action selection.
- Bypass BasePlayer's common sizing path by overriding `select_action` in subclasses.
- Expose native engine state or an observer's private records as public UI output.

## References

- [ARCH-001](ARCH-001-clean-architecture.md)
- [ARCH-012](ARCH-012-pokerkit-game-engine.md)
- [Architecture](../ARCHITECTURE.md)
- [Roadmap](../../INSTRUCTION.md)
