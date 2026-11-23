Intent: Q-learning vacuum robot lab
Problem

Build a simulated vacuum robot that learns how to navigate this grid through interaction:

text
start  0   0   0
0      X   0   0
0      0   0   0
0     -1   0  10

The agent is not given transition probabilities T or a reward function R. It must learn an action-value table from observed transitions and rewards using tabular Q-learning.
Objective

Learn a policy that reaches the +10 goal from the upper-left start while avoiding the wall and, when possible, the -1 penalty. Optimize expected discounted return, rather than hard-coding a route.
Scope and assumptions

The assignment does not fully define environment behavior. Use these explicit baseline assumptions, shared with spec.md:

    Coordinates are zero-based (row, column); start is (0, 0).

    X at (1, 1) is an impassable wall.

    +10 at (3, 3) is a terminal goal, rewarded on entry.

    -1 at (3, 1) is a nonterminal penalty, charged on every entry.

    All other cells, including start, have entry reward 0.

    Movement is deterministic: up, right, down, left.

    Invalid moves leave the robot in place with reward 0.

    The simulator implements movement and reward rules, but the agent cannot inspect those rules or any T/R tables.

    The robot name is thematic: this baseline models navigation, not dirt collection. Cleaning would require additional state and reward rules.

These are design choices, not facts supplied by the assignment. Revise them consistently if the instructor specifies different semantics, especially whether -1 is terminal.
Deliverables

    A small Python simulator and tabular Q-learning agent.

    Automated environment, learning-update, and integration tests.

    Training metrics, a learned policy grid, and a greedy evaluation trajectory.

    A README explaining assumptions, commands, configuration, and observed results.

Success

A reproducible trained policy reaches the goal without touching the wall or entering the penalty cell. In this baseline, a shortest safe route takes six actions; do not require a particular route because several are equally good.
Non-goals

Physical robot control, sensors, neural networks, model-based planning, stochastic motion, coverage optimization, and claims of guaranteed convergence from a finite training run.
