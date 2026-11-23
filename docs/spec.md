Specification: Q-learning vacuum robot
1. Environment contract

Use Python 3, NumPy for the Q-table and random sampling, and pytest for tests. No RL framework is required.

The grid is 4 by 4. Coordinates are (row, column), with row 0 at the top.
Item	Definition
Start	(0, 0)
Wall	(1, 1)
Goal	(3, 3), terminal
Penalty	(3, 1), nonterminal
Actions	0=up, 1=right, 2=down, 3=left
State encoding	state_id = 4 * row + column
Q-table	Shape (16, 4), initially all zeros

The wall row in the Q-table is unused. Terminal-state action values remain zero and are never updated.
API

python
reset() -> int
step(action: int) -> tuple[int, float, bool, dict]
render(policy=None) -> str

reset returns the start state. step returns (next_state, reward, terminated, info). The environment does not manage the training time limit. render is for humans and evaluation, not agent observation.
Transition and reward semantics

    Compute the neighboring cell for the selected action.

    If outside the grid or into X, stay in the current cell and return reward 0.

    Otherwise move and return the destination's reward: +10 at the goal, -1 at the penalty, or 0 elsewhere.

    Set terminated=True only on entry into the goal.

    Raise ValueError for an action outside 0..3. Raise RuntimeError for step calls after termination until reset.

The agent receives only the current state and results of interactions. Knowing the state/action dimensions does not grant access to T or R. The simulator must implement these rules even though the learner does not know them.
2. Learning algorithm

Use off-policy, one-step tabular Q-learning with epsilon-greedy behavior.

For an observed (s, a, r, next_s, terminated):

text
target = r                                  if terminated
         r + gamma * max(Q[next_s, :])      otherwise
Q[s, a] += alpha * (target - Q[s, a])

Choose a uniformly random action with probability epsilon. Otherwise choose uniformly among actions tied for the highest Q-value. All four actions remain available; do not use map-based action masking.
Defaults
Parameter	Default
alpha	0.1
gamma	0.95
training episodes	5000
maximum steps per episode	100
epsilon start	1.0
epsilon minimum	0.05
epsilon decay per episode	0.995
seed	42

Use epsilon(k) = max(epsilon_min, epsilon_start * epsilon_decay**k), where k is the zero-based episode index. Validate parameter ranges and expose these settings through CLI arguments.

A time-limit cutoff is truncation, not a terminal goal: bootstrap on the last observed transition, then reset. A transition reaching the goal on the final allowed step is a success, not a truncation. Use an injected seeded random generator for all stochastic choices.
3. Training and evaluation

Reset to start each episode. Select an action, call step, update Q, and repeat until termination or the step limit. Never provide an expert route to training.

Record episode index, epsilon, undiscounted return, step count, success, penalty entries, and truncation status in a CSV. Save the Q-table as .npy and configuration plus seed as JSON.

Evaluate the frozen Q-table for 100 episodes with epsilon=0 and a separate seeded generator. Do not update Q or decay epsilon during evaluation. Report success rate, mean return, mean successful-episode length, penalty entries, and truncations. If there are no successes, report successful-episode length as unavailable.

Render one policy arrow per nonterminal traversable cell, plus S, X, P, and G markers or a separate legend. Render one bounded evaluation trajectory. When displaying a single arrow, use the first maximizing action in action-ID order; runtime greedy ties remain randomly broken.
4. Acceptance criteria

    Unit tests verify reset, boundaries, wall collisions, ordinary rewards, repeated penalty entry, goal reward, and terminal guards.

    Update tests verify both bootstrapped and terminal targets numerically.

    Tests distinguish time-limit truncation from terminal transitions.

    Identical configuration and seed reproduce the same Q-table and training metrics.

    For the default configuration and seed, all 100 greedy evaluation episodes reach the goal, avoid the penalty, and finish in six actions; if this fails, diagnose and report it rather than substituting a fixed route.

    The goal reward is paid once per episode, only on entry.

    Training has no direct access to grid contents, transition logic, reward lookup, or a planning oracle.

The evaluation gate is a practical lab target, not a theorem that these finite-run hyperparameters always converge. The six-action reference is an environment-specific test oracle, not an input to learning.
5. Algorithm references

    Sutton and Barto, Reinforcement Learning: An Introduction, second edition, section 6.5:
    https://web.stanford.edu/class/psych209/Readings/SuttonBartoIPRLBook2ndEd.pdf

    Christopher Mutschler, Model-Free Control, terminal bootstrap convention:
    https://download.cmutschler.de/lectures/UTN_RL_2026/04_Model-free_Control-v12.html
