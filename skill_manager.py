"""Standalone folder-based skills (Python 3.10+, standard library only).

Contract::

    manager = SkillManager(workspace_root, threshold=0.25)
    skills = manager.discover()  # tuple[Skill, ...]; diagnostics in manager.errors
    result = manager.match(prompt)  # MatchResult; does not activate
    if result.selected_skill:
        skill = manager.activate(result.selected_skill.name)
        instructions = manager.active_instructions()

Call discover() before matching or activation. Rediscovery replaces the snapshot
and clears activation. Unknown names raise KeyError; invalid names/configuration
raise ValueError. activate() returns a Skill containing name, description, source
path, body instructions, and full original SKILL.md text. active_instructions()
returns the complete body (without frontmatter), or '' when inactive. Skills are
snapshots: rediscover to load edits. No code or referenced resources are executed.

Matching uses case-folded alphanumeric token counts from name + description,
removes common English stopwords, and computes cosine similarity. Ties sort by
name; a zero score never selects, even with threshold=0. Ranked candidates include
all valid skills. Threshold is inclusive and must be finite in [0, 1].

Frontmatter supports a deliberately small YAML-style subset: scalar strings
(plain, JSON double-quoted, YAML single-quoted) and indented >, >-, |, |- blocks.
Other YAML structures/tags/aliases are rejected, not evaluated. Only name and
description fields are accepted. Names allow letters, digits, '_' and '-'.
Invalid skills are skipped with diagnostics; duplicate names exclude every copy.
Symlinks at skills/, skill folders, and SKILL.md are rejected, including internal
links. This validates ordinary filesystem paths, not concurrent hostile changes.
"""

import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

_NAME = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]*\Z")
_STOP = frozenset(['a', 'an', 'and', 'are', 'as', 'at', 'be', 'before', 'by', 'for', 'from', 'in', 'is', 'it', 'of', 'on', 'or', 'the', 'to', 'with'])


@dataclass(frozen=True)
class Skill:
    name: str
    description: str
    path: Path
    instructions: str
    full_text: str


@dataclass(frozen=True)
class CandidateScore:
    skill: Skill
    score: float


@dataclass(frozen=True)
class MatchResult:
    selected_skill: Skill | None
    score: float
    threshold: float
    candidates: tuple[CandidateScore, ...]
    reason: str


def _parse(text: str, path: Path) -> Skill:
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip() != '---':
        raise ValueError('missing frontmatter')
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == '---'), None)
    if end is None:
        raise ValueError('unclosed frontmatter')
    metadata = {}
    i = 1
    while i < end:
        line = lines[i].rstrip('\r\n')
        i += 1
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        match = re.fullmatch(r'(name|description):\s*(.*)', line)
        if not match or match[1] in metadata:
            raise ValueError('unsupported or duplicate metadata field')
        key, value = match.groups()
        if value in ('>', '>-', '|', '|-'):
            block = []
            while i < end and (not lines[i].strip() or lines[i][0].isspace()):
                block.append(lines[i].strip())
                i += 1
            value = (' ' if value.startswith('>') else '\n').join(block).strip()
        elif value.startswith('"'):
            try:
                value = json.loads(value)
            except ValueError as exc:
                raise ValueError('invalid quoted scalar') from exc
        elif value.startswith("'"):
            if not re.fullmatch(r"'(?:[^']|'')*'", value):
                raise ValueError('invalid quoted scalar')
            value = value[1:-1].replace("''", "'")
        elif (not value or value[0] in '[{&*!|>-' or ': ' in value
              or value.lower() in ('null', '~', 'true', 'false')
              or re.fullmatch(r'[+-]?\d+(\.\d+)?', value)):
            raise ValueError('expected a string scalar')
        if not isinstance(value, str) or not value.strip():
            raise ValueError('empty metadata')
        metadata[key] = value.strip()
    if set(metadata) != {'name', 'description'} or not _NAME.fullmatch(metadata['name']):
        raise ValueError('name and description required; name must be a safe identifier')
    body = ''.join(lines[end + 1:])
    if not body.strip():
        raise ValueError('empty instructions')
    return Skill(metadata['name'], metadata['description'], path, body, text)


def _tokens(text: str) -> Counter:
    return Counter(t for t in re.findall(r'[^\W_]+', text.casefold()) if t not in _STOP)


class _ThresholdTypeError(TypeError, ValueError):
    """Invalid threshold type; retain ValueError compatibility for callers."""


class SkillManager:
    """Discover trusted instruction text without importing the agent or Ollama."""

    def __init__(self, workspace_root: str | Path, threshold: float = 0.25):
        if isinstance(threshold, bool) or not isinstance(threshold, (float, int)):
            raise _ThresholdTypeError('threshold must be a number in [0, 1]')
        if not math.isfinite(threshold) or not 0 <= threshold <= 1:
            raise ValueError('threshold must be finite and in [0, 1]')
        self.workspace_root = Path(workspace_root).resolve()
        if not self.workspace_root.is_dir():
            raise ValueError('workspace_root must be an existing directory')
        self._threshold = float(threshold)
        self._skills: dict[str, Skill] = {}
        self._active: Skill | None = None
        self.errors: tuple[str, ...] = ()

    @property
    def threshold(self) -> float:
        return self._threshold

    def discover(self) -> tuple[Skill, ...]:
        """Replace the catalog; skip invalid entries with errors, never follow links."""
        self._skills = {}
        self._active = None
        errors = []
        duplicates = set()
        root = self.workspace_root / 'skills'
        try:
            if root.is_symlink():
                raise ValueError('symlinked skills directory')
            if not root.exists():
                self.errors = ('skills directory is missing',)
                return ()
            if not root.is_dir():
                raise ValueError('skills path is not a directory')
            for folder in sorted(root.iterdir()):
                path = folder / 'SKILL.md'
                try:
                    if folder.is_symlink():
                        raise ValueError('symlinked skill folder')
                    if not folder.is_dir():
                        continue
                    if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
                        raise ValueError('unsafe skill path')
                    if not path.is_file():
                        raise ValueError('SKILL.md is missing or not a regular file')
                    skill = _parse(path.read_text(encoding='utf-8'), path)
                    if skill.name in self._skills or skill.name in duplicates:
                        self._skills.pop(skill.name, None)
                        duplicates.add(skill.name)
                        raise ValueError(f'duplicate name: {skill.name}')
                    self._skills[skill.name] = skill
                except (OSError, ValueError, RuntimeError) as exc:
                    errors.append(f'{folder.name}: {exc}')
        except (OSError, ValueError, RuntimeError) as exc:
            errors.append(f'skills: {exc}')
        self.errors = tuple(errors)
        return tuple(self._skills[name] for name in sorted(self._skills))

    def match(self, prompt: str) -> MatchResult:
        """Rank catalog metadata without changing activation."""
        if not isinstance(prompt, str):
            raise TypeError('prompt must be a string')
        query = _tokens(prompt)
        query_norm = math.sqrt(sum(n * n for n in query.values()))
        candidates = []
        for skill in self._skills.values():
            vector = _tokens(skill.name + ' ' + skill.description)
            norm = query_norm * math.sqrt(sum(n * n for n in vector.values()))
            score = sum(n * vector[t] for t, n in query.items()) / norm if norm else 0.0
            candidates.append(CandidateScore(skill, min(1.0, score)))
        ranked = tuple(sorted(candidates, key=lambda c: (-c.score, c.skill.name)))
        score = ranked[0].score if ranked else 0.0
        selected = ranked[0].skill if ranked and score > 0 and score >= self.threshold else None
        reason = ('selected: score meets threshold' if selected else
                  'rejected: no valid skills' if not ranked else
                  'rejected: no token overlap' if score == 0 else
                  'rejected: score below threshold')
        return MatchResult(selected, score, self.threshold, ranked, reason)

    def activate(self, skill_name: str) -> Skill:
        """Activate an exact metadata name, regardless of matching score."""
        if not isinstance(skill_name, str) or not _NAME.fullmatch(skill_name):
            raise ValueError('invalid skill name')
        skill = self._skills[skill_name]
        self._active = skill
        return skill

    def active_instructions(self) -> str:
        """Return active body text, or an empty string when inactive."""
        return self._active.instructions if self._active else ''
