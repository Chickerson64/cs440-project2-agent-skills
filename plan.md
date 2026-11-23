# Implementation & Verification Plan

## Phase 1: Repository Setup & Lab 5 Skill Placement
1. Place the Lab 5 `SKILL.md` file at `skills/environment-contract/SKILL.md` inside the repository root[cite: 2, 5].
2. Verify `SkillManager(Path(".")).discover()` loads `environment-contract` with zero errors[cite: 2, 5].

## Phase 2: `MiniAgent` Integration (`mini_coding_agent.py`)
1. **Initialization & Discovery:**
   - Import `SkillManager` from `skill_manager`[cite: 5].
   - Add `skill_threshold=0.25` and `skill_log_path=None` parameters to `MiniAgent.__init__`[cite: 5, 7].
   - Initialize `self.skill_manager = SkillManager(self.root, threshold=skill_threshold)` and call `self.skill_manager.discover()` before `build_tools()` and `build_prefix()`[cite: 5, 7].
   - Default `self.skill_log_path` to `Path(self.session_store.root).parent / "skills.log"`[cite: 7].
2. **Logging Helper (`log_skill_event`):**
   - Implement `MiniAgent.log_skill_event(self, event, prompt, match_result=None, executed_skill=None)` that creates parent directories if needed and appends a single serialized JSON line to `self.skill_log_path`.
3. **Tool & Prefix Registration:**
   - In `build_tools()`, register `use_skill` (`schema={"name": "str"}`, `risky=False`) when `self.skill_manager._skills` is non-empty[cite: 5, 7].
   - In `validate_tool()` and `tool_example()`, add validation and example formatting for `use_skill`[cite: 7].
   - Implement `tool_use_skill(self, args)` to activate the named skill, log `tool_activate`, and return the skill instructions[cite: 5].
   - In `build_prefix()`, append an `Available skills:` block listing each discovered skill's `name` and `description`[cite: 5, 7].
4. **Prompt Injection & `ask()` Hook:**
   - Update `prompt(self, user_message)` to include `Active skill (<name>):\n<instructions>` whenever `self.skill_manager.active_instructions()` is non-empty[cite: 5, 7].
   - Update `ask(self, user_message)` to run `match()` -> conditional `activate()` -> `log_skill_event("prompt_match", ...)` prior to entering the `while` loop[cite: 5, 7].
   - Update `reset()` to call `self.skill_manager.discover()` so active skill state resets alongside session history[cite: 5, 7].
5. **CLI & REPL:**
   - Add `--skill-threshold` to `build_arg_parser()` and pass it through `build_agent()`[cite: 7].
   - Add `/skills` to `HELP_TEXT`, `HELP_DETAILS`, and the `main()` REPL loop[cite: 7].

## Phase 3: Automated Testing (`tests/test_mini_coding_agent.py`)
Add unit tests using `FakeModelClient` and `tmp_path` covering[cite: 4]:
1. **Prompt Auto-Activation & Injection:** Verify a prompt matching a skill's description activates the skill, injects its instructions into `FakeModelClient.prompts[0]`, and writes a `prompt_match` entry to `skills.log`[cite: 4, 5, 7].
2. **Non-Matching Prompt:** Verify a low-similarity prompt leaves `active_instructions()` empty and logs `executed_skill: null` with `reason: "rejected: ..."`[cite: 5].
3. **Mid-Execution Activation (`use_skill`):** Verify the model can call `<tool>{"name":"use_skill","args":{"name":"demo"}}</tool>` after a non-matching prompt, receive the instructions, see them injected in step 2's prompt, and log `tool_activate` to `skills.log`[cite: 5, 7].
4. **Validation & Error Handling:** Verify `use_skill` with an unknown skill name returns an error without crashing[cite: 7].
5. **Regression Check:** Run `pytest` across both `test_skill_manager.py` and `test_mini_coding_agent.py` to confirm all existing tests pass[cite: 3, 4].

## Phase 4: Lab 4 End-to-End Execution
1. Run `mini-coding-agent` in the workspace with a prompt requesting the public interface contract for the Lab 4 4x4 vacuum MDP environment (`Start=(0,3)`, `Obstacle=(1,1)`, `Trap=(3,1)`, `Recharge=(3,3)`, 80/10/10 transitions, living costs `-0.04, -1.0, -5.0`)[cite: 13].
2. Verify that `environment-contract` triggers automatically (or via `use_skill`), outputs the structured `Public interface`, `Learner-visible information`, `Private simulator details`, and `Assumptions and blockers` sections defined in `skills/environment-contract/SKILL.md`, and records the full trace in `.mini-coding-agent/skills.log`[cite: 2].