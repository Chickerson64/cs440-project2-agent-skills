Implementation plan: Q-learning vacuum robot
1. Project layout

text
intent.md
spec.md
plan.md
README.md
requirements.txt
src/vacuum_rl/
    __init__.py
    environment.py
    agent.py
    train.py
    evaluate.py
    cli.py
tests/
    test_environment.py
    test_agent.py
    test_training.py
artifacts/                 # generated outputs; not source code

2. Implement and test the simulator

    Encode the grid and coordinate/state conversions.

    Implement reset, step, and text rendering according to spec.md.

    Keep simulator internals out of the agent interface.

    Test all boundary directions, wall collisions from adjacent cells, and a complete route to the goal.

    Test leaving and re-entering the penalty, invalid action handling, and step-after-terminal behavior.

Exit criterion: environment tests pass independently of any learning implementation.
3. Implement and test the agent

    Allocate the zero-initialized (16, 4) Q-table.

    Implement epsilon-greedy action selection with uniform random tie-breaking.

    Implement the terminal-aware Q-learning update.

    Inject the random generator; add Q-table save/load support.

    Test epsilon=1 exploration, epsilon=0 greedy selection, ties, and reproducibility.

    Numeric update fixture: with Q[s,a]=1, reward=2, next maximum=4, alpha=0.1 and gamma=0.95, expect 1.48 when nonterminal and 1.10 when terminal.

Exit criterion: action-selection and update tests pass without training.
4. Build the training loop

    Add configurable defaults and validation from spec.md.

    Apply the epsilon schedule by episode index.

    Interact only through reset and step; update Q after each transition.

    Handle terminal and truncated episodes separately.

    Log metrics and save the Q-table plus configuration.

    Add a short smoke test and a same-seed reproducibility test.

Exit criterion: training completes, produces reloadable artifacts, and does not hang.
5. Evaluate the learned policy

    Load the saved Q-table into an evaluation-only path.

    Run 100 greedy episodes without changing Q.

    Report success rate, returns, successful lengths, penalties, and truncations.

    Print a policy grid and an example trajectory, bounded by the step limit.

    Check the default-run acceptance gate: 100% success, six actions per episode, no penalty entries.

    Example safe route for testing only: right, right, right, down, down, down. Never use it to initialize Q or choose training actions.

Exit criterion: evaluation metrics are computed from actual rollouts, and Q is unchanged by evaluation.
6. Document and validate

    Document setup and the implemented CLI commands in README.md.

    Explain that unknown T and R means unknown to the learner, not absent from the simulator.

    State all environment assumptions, particularly nonterminal -1 and terminal +10.

    Explain the Q-learning update, exploration schedule, and truncation handling.

    Run all tests and the full default experiment; record actual results, not promised results.

    Optionally run seeds 0 through 9 and report variation separately from the default-run gate.

Risks and mitigations
Risk	Mitigation
Instructor intended different rewards or terminal cells	Confirm semantics and update all three documents together
Zero-reward loops or insufficient exploration	Bound episodes; inspect metrics, epsilon, and action selection
Reward or termination bugs	Test environment independently before tuning training
Accidental model-based solution	Restrict training to the public interaction interface
Treating navigation as cleaning	Keep cleaning outside scope until dirt state and rewards are defined
Overclaiming convergence	Report empirical results and configuration; make no finite-run guarantee
