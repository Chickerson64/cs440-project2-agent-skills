# Specification: Agent Skills Component Integration

## 1. Architecture & Component Placement
This integration extends `MiniAgent` in `mini_coding_agent.py` as **Component 7: Agent Skills** alongside the existing six components (`WorkspaceContext`, prompt assembly, structured tools, context reduction, `SessionStore`, and `delegate`):

- **Dependency:** `MiniAgent` imports `SkillManager` from `skill_manager.py` and initializes `self.skill_manager = SkillManager(self.root, threshold=skill_threshold)` during `__init__`[cite: 5, 7].
- **Discovery Lifecycle:** `self.skill_manager.discover()` runs once at agent initialization (and upon `/reset` or explicit rediscovery), caching valid skills in memory[cite: 5, 7]. Child agents spawned by `tool_delegate` receive `skill_threshold` and run independent discovery on `self.root`[cite: 5, 7].

## 2. Trigger Mechanisms

### A. Automatic Prompt Trigger (Pre-Loop)
At the start of `MiniAgent.ask(user_message)` (before the model loop begins):
1. Call `result = self.skill_manager.match(user_message)`[cite: 5].
2. If `result.selected_skill` is not `None`, call `self.skill_manager.activate(result.selected_skill.name)`[cite: 5].
3. If `result.selected_skill` is `None`, leave any previously active skill unchanged (or inactive if none was active)[cite: 5].
4. Write a `prompt_match` log record to `.mini-coding-agent/skills.log` regardless of whether a skill met the threshold[cite: 5].

### B. Mid-Execution Trigger (`use_skill` Tool)
Register a safe (`risky=False`) structured tool in `MiniAgent.build_tools()` whenever one or more valid skills are discovered[cite: 5, 7]:
- **Name:** `use_skill`
- **Schema:** `{"name": "str"}`
- **Description:** `"Activate a specialized skill by name to load its procedure instructions."`
- **Validation (`validate_tool`):** Reject empty names (`ValueError("name must not be empty")`) or unknown skill names (`ValueError(f"unknown skill '{skill_name}'")`) before execution[cite: 5, 7].
- **Execution (`tool_use_skill`):**
  1. Call `skill = self.skill_manager.activate(skill_name)`[cite: 5].
  2. Write a `tool_activate` log record to `.mini-coding-agent/skills.log`.
  3. Return a confirmation string plus the activated instructions (e.g., `f"activated skill '{skill.name}'\n\n{skill.instructions}"`) so the model immediately sees the procedure in both the tool output and the injected prompt section[cite: 5, 7].

## 3. Prompt Assembly & Cache Preservation
- **Static Prefix (`build_prefix`):** List available skill names and descriptions in the static prefix (e.g., `Available skills:\n- environment-contract: Establish or review...`) so the LLM knows what skills exist for mid-execution `use_skill` calls without breaking prefix cacheability[cite: 2, 7].
- **Dynamic Section (`prompt`):** Insert an `Active skill:` section between `Memory:` and `Transcript:` when `self.skill_manager.active_instructions()` is non-empty[cite: 5, 7]:
  ```text
  Active skill (<skill_name>):
  <active_instructions>
  