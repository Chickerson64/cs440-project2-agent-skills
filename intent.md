# Intent: Agent Skills Runtime Integration

## Problem Statement
`SkillManager` (`skill_manager.py`) provides standalone folder discovery (`skills/<folder>/SKILL.md`), frontmatter parsing, cosine-similarity ranking, and skill activation, but `mini_coding_agent.py` does not yet instantiate or invoke it. Without runtime integration, the agent cannot automatically match user prompts to skills, trigger skills mid-execution when needed, inject active skill instructions into model prompts, or record auditable logs of skill matching and execution.

## Goals
1. **Prompt-Driven Skill Triggering:** Automatically match each incoming user prompt against discovered skills in `skills/` and activate the top-scoring skill when it meets the configured similarity threshold.
2. **Mid-Execution Skill Triggering:** Expose a safe `use_skill` tool (and catalog summary) so the LLM can explicitly activate and follow a skill during its multi-step execution loop even if the initial prompt did not match.
3. **Prompt Context Injection:** Inject `SkillManager.active_instructions()` into `MiniAgent.prompt()` as a dedicated dynamic section while keeping `MiniAgent.prefix` static for prompt-cache reuse[cite: 5, 7].
4. **Structured Audit Logging (`skills.log`):** Persist every prompt evaluation, similarity check (candidate scores, threshold, selection reason), and skill activation/execution event to `.mini-coding-agent/skills.log`[cite: 5, 7].
5. **End-to-End Validation on Lab 4:** Place the `environment-contract` skill (`skills/environment-contract/SKILL.md`) in the workspace and verify that `mini-coding-agent` triggers it to establish the 4x4 grid environment contract for the Lab 4 vacuum MDP task[cite: 2, 13].

## Non-Goals
- Modifying the matching algorithm, YAML parser, or security validation rules inside `skill_manager.py` (already implemented and tested in `test_skill_manager.py`)[cite: 3, 5].
- Executing arbitrary scripts or external files referenced inside `SKILL.md` (skills remain instruction-only snapshots).

## Success Criteria
- Submitting a matching prompt or invoking `use_skill` injects the active `SKILL.md` body into subsequent model prompts[cite: 5, 7].
- `.mini-coding-agent/skills.log` records JSON-line entries containing the prompt/trigger source, similarity scores, threshold, reason, and activated skill name[cite: 5, 7].
- Automated unit tests verify prompt matching, mid-execution `use_skill` calls, instruction injection, and `skills.log` output without regressions in existing agent or skill tests[cite: 3, 4].
- Running `mini-coding-agent` on the Lab 4 vacuum MDP prompt activates `environment-contract` and produces the required public interface contract[cite: 2, 13].