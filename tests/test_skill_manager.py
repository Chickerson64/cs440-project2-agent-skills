import hashlib
from pathlib import Path

import pytest

from skill_manager import SkillManager


def write_skill(root, folder='demo', name='demo', description='python testing', body='Do the task.\n'):
    path = root / 'skills' / folder / 'SKILL.md'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f'---\nname: {name}\ndescription: {description}\n---\n{body}', encoding='utf-8')
    return path


def test_discover_and_activation(tmp_path):
    path = write_skill(tmp_path, body='# Full instructions\n\nKeep every line.\n')
    manager = SkillManager(tmp_path)
    assert manager.active_instructions() == ''
    skills = manager.discover()
    assert len(skills) == 1
    skill = manager.activate('demo')
    assert skill == skills[0]
    assert skill.path == path
    assert skill.full_text == path.read_text()
    assert manager.active_instructions() == '# Full instructions\n\nKeep every line.\n'
    assert manager.errors == ()
    manager.discover()
    assert manager.active_instructions() == ''


def test_match_rank_threshold_and_state(tmp_path):
    write_skill(tmp_path, 'z', 'z', 'python testing')
    write_skill(tmp_path, 'a', 'a', 'python testing')
    write_skill(tmp_path, 'c', 'c', 'garden flowers')
    manager = SkillManager(tmp_path)
    manager.discover()
    result = manager.match('PYTHON testing!')
    assert result.selected_skill.name == 'a'
    assert result.score == pytest.approx(1.0)
    assert result.threshold == 0.25
    assert [c.skill.name for c in result.candidates] == ['a', 'z', 'c']
    assert result.candidates[-1].score == 0
    assert 'selected' in result.reason
    assert manager.active_instructions() == ''
    manager.activate('c')
    assert manager.match('python').selected_skill.name == 'a'
    assert manager.active_instructions() == 'Do the task.\n'
    strict = SkillManager(tmp_path, threshold=1)
    strict.discover()
    assert strict.match('python').selected_skill is None
    assert 'below threshold' in strict.match('python').reason
    assert strict.activate('c').name == 'c'


@pytest.mark.parametrize('prompt', ['', 'the and for', 'volcano astronomy'])
@pytest.mark.parametrize('threshold', [0, 0.25, 1])
def test_nonmatch(tmp_path, prompt, threshold):
    write_skill(tmp_path)
    manager = SkillManager(tmp_path, threshold)
    manager.discover()
    result = manager.match(prompt)
    assert result.selected_skill is None
    assert result.score == 0
    assert 'no token overlap' in result.reason


def test_missing_directory_and_invalid_root(tmp_path):
    manager = SkillManager(tmp_path)
    assert manager.discover() == ()
    assert manager.errors
    assert 'no valid skills' in manager.match('python').reason
    with pytest.raises(ValueError):
        SkillManager(tmp_path / 'missing')
    (tmp_path / 'skills').write_text('file')
    assert manager.discover() == ()
    assert 'not a directory' in manager.errors[0]


@pytest.mark.parametrize('threshold', [-1, 2, float('nan'), float('inf'), '0.2', None, True])
def test_invalid_threshold(tmp_path, threshold):
    with pytest.raises(ValueError):
        SkillManager(tmp_path, threshold)


@pytest.mark.parametrize('metadata', [
    'name: demo', 'description: testing', 'name: ../escape\ndescription: testing',
    'name: demo\nname: other\ndescription: testing',
    'name: demo\ndescription: [testing]', 'name: demo\ndescription: null',
    'name: demo\ndescription: "unterminated', 'name: demo\ndescription: &alias',
    'name: demo\ndescription: testing\nextra: unsupported',
    'name: demo\ndescription: ""', 'name: demo\ndescription: 123',
])
def test_malformed_metadata(tmp_path, metadata):
    path = write_skill(tmp_path)
    path.write_text(f'---\n{metadata}\n---\nInstructions')
    manager = SkillManager(tmp_path)
    assert manager.discover() == ()
    assert len(manager.errors) == 1


@pytest.mark.parametrize('text', ['No frontmatter', '---\nname: demo', '---\nname: demo\ndescription: testing\n---\n', '\xff'])
def test_invalid_files(tmp_path, text):
    path = write_skill(tmp_path)
    path.write_bytes(text.encode('latin1'))
    manager = SkillManager(tmp_path)
    assert manager.discover() == ()
    assert manager.errors


@pytest.mark.parametrize('description,expected', [
    ('>-\n  Review the grid\n  environment interface.', 'Review the grid environment interface.'),
    ('|\n  First line\n  Second line', 'First line\nSecond line'),
    ('"Review: grid"', 'Review: grid'),
    ("'Learner''s interface'", "Learner's interface"),
])
def test_supported_scalars(tmp_path, description, expected):
    write_skill(tmp_path, description=description)
    skill, = SkillManager(tmp_path).discover()
    assert skill.description == expected


def test_duplicate_names_exclude_all_copies(tmp_path):
    for folder in ['a', 'b', 'c']:
        write_skill(tmp_path, folder, name='duplicate')
    write_skill(tmp_path, 'valid', name='valid')
    manager = SkillManager(tmp_path)
    assert [s.name for s in manager.discover()] == ['valid']
    assert len(manager.errors) == 2
    with pytest.raises(KeyError):
        manager.activate('duplicate')


@pytest.mark.parametrize('name', ['../demo', '/tmp/demo', '', 'a/b', None])
def test_invalid_activation_name(tmp_path, name):
    manager = SkillManager(tmp_path)
    with pytest.raises(ValueError):
        manager.activate(name)
    with pytest.raises(KeyError):
        manager.activate('unknown')


@pytest.mark.parametrize('kind', ['root', 'folder', 'file'])
def test_symlink_escapes(tmp_path, kind):
    workspace = tmp_path / 'workspace'
    workspace.mkdir()
    outside = tmp_path / 'outside'
    outside.mkdir()
    external = write_skill(outside)
    if kind == 'root':
        (workspace / 'skills').symlink_to(outside / 'skills', target_is_directory=True)
    elif kind == 'folder':
        (workspace / 'skills').mkdir()
        (workspace / 'skills' / 'demo').symlink_to(external.parent, target_is_directory=True)
    else:
        folder = workspace / 'skills' / 'demo'
        folder.mkdir(parents=True)
        (folder / 'SKILL.md').symlink_to(external)
    manager = SkillManager(workspace)
    assert manager.discover() == ()
    assert manager.errors


def test_missing_skill_and_nonrecursive_discovery(tmp_path):
    (tmp_path / 'skills' / 'empty').mkdir(parents=True)
    write_skill(tmp_path / 'skills' / 'nested')
    manager = SkillManager(tmp_path)
    assert manager.discover() == ()
    assert len(manager.errors) == 2


def test_original_environment_contract():
    root = Path(__file__).resolve().parents[1]
    manager = SkillManager(root)
    skill, = manager.discover()
    assert skill.name == 'environment-contract'
    assert skill.description == ('Establish or review the public interface between a grid environment '
                                 'and a learner before implementation or integration.')
    # Git blob hash of the original SKILL.md on lab5-codex-completion.
    data = skill.full_text.encode()
    assert hashlib.sha1(f'blob {len(data)}\0'.encode() + data).hexdigest() == '6ff0767d066aa9377b5f79e0527f36c8b383541f'
    assert manager.match('review public interface grid environment learner').selected_skill == skill
    assert manager.match('write a chocolate cake recipe').selected_skill is None
