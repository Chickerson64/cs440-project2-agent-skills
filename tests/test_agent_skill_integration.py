import json
from unittest.mock import patch

import pytest

from mini_coding_agent import FakeModelClient, MiniAgent, SessionStore, WorkspaceContext

INSTRUCTIONS = 'SKILL BODY SENTINEL: inspect carefully; never bypass approval.'


def make_agent(tmp_path, outputs, *, skill=True, **kwargs):
    if skill:
        folder = tmp_path / 'skills' / 'review'
        folder.mkdir(parents=True, exist_ok=True)
        (folder / 'SKILL.md').write_text(
            '---\nname: review\ndescription: inspect python interface\n---\n' + INSTRUCTIONS,
            encoding='utf-8',
        )
    workspace = WorkspaceContext.build(tmp_path)
    client = FakeModelClient(outputs)
    agent = MiniAgent(client, workspace, SessionStore(tmp_path / '.mini-coding-agent' / 'sessions'), **kwargs)
    return agent, client


def events(tmp_path):
    return [json.loads(line) for line in
            (tmp_path / '.mini-coding-agent' / 'skill-events.jsonl').read_text().splitlines()]


def tool(name, **args):
    return '<tool>' + json.dumps({'name': name, 'args': args}) + '</tool>'


def test_automatic_matching_injection_logging_and_no_stale_instructions(tmp_path):
    agent, client = make_agent(tmp_path, ['<final>Reviewed.</final>', '<final>Recipe.</final>'])
    assert agent.ask('inspect python interface') == 'Reviewed.'
    assert INSTRUCTIONS in client.prompts[0]
    assert 'Active skill: review' in client.prompts[0]
    assert 'Purpose: inspect python interface' in client.prompts[0]
    first_bytes = (tmp_path / '.mini-coding-agent' / 'skill-events.jsonl').read_bytes()
    agent.ask('chocolate cake recipe')
    assert INSTRUCTIONS not in client.prompts[1]
    assert 'Active skill:' not in client.prompts[1]
    assert 'review: inspect python interface' in client.prompts[1]
    assert (tmp_path / '.mini-coding-agent' / 'skill-events.jsonl').read_bytes().startswith(first_bytes)
    records = events(tmp_path)
    matched = next(e for e in records if e['event'] == 'matched')
    assert matched['user_prompt'] == 'inspect python interface'
    assert matched['threshold'] == 0.25
    assert matched['candidates'][0]['name'] == 'review'
    assert matched['candidates'][0]['score'] > 0.25
    activated = next(e for e in records if e['event'] == 'activated')
    assert activated['activation_method'] == 'automatic'
    assert activated['selected_skill'] == 'review'
    assert activated['source_path'].endswith('skills/review/SKILL.md')
    assert activated['status'] == 'instructions_loaded'
    assert all(e['timestamp'] and e['session_id'] == agent.session['id'] for e in records)
    assert not any(e['verified_completion'] for e in records)
    assert len({e['turn_id'] for e in records if e['turn_id']}) == 2
    assert records[-1]['status'] == 'model_final'
    assert records[-1]['selected_skill'] is None


def test_dynamic_activation_affects_next_prompt_only(tmp_path):
    agent, client = make_agent(tmp_path, [tool('activate_skill', skill_name='review'), '<final>Done.</final>', '<final>Cake.</final>'])
    agent.ask('chocolate cake')
    assert INSTRUCTIONS not in client.prompts[0]
    assert INSTRUCTIONS in client.prompts[1]
    records = events(tmp_path)
    activation = next(e for e in records if e['event'] == 'activated')
    assert activation['activation_method'] == 'tool'
    assert next(e for e in records if e['event'] == 'matched')['matched_skill'] is None
    assert [e['event'] for e in records].index('attempted_execution') < [e['event'] for e in records].index('activated')
    assert any(e['event'] == 'tool_result' and e['tool'] == 'activate_skill' for e in records)
    agent.ask('cake')
    assert INSTRUCTIONS not in client.prompts[-1]
    assert all(INSTRUCTIONS not in item['content'] for item in agent.session['history'])


@pytest.mark.parametrize('name', ['../review', '/tmp/review', 'unknown', '', None, 42])
def test_activation_validation(tmp_path, name):
    agent, client = make_agent(tmp_path, [tool('activate_skill', skill_name=name), '<final>Done.</final>'])
    agent.ask('cake')
    assert INSTRUCTIONS not in client.prompts[-1]
    records = events(tmp_path)
    assert not any(e['event'] == 'activated' for e in records)
    result = next(e for e in records if e['event'] == 'tool_result')
    assert result['error'].startswith('error: invalid arguments')
    assert records[-1]['errors']


@pytest.mark.parametrize('policy', ['never', 'ask'])
@pytest.mark.parametrize('action,args', [
    ('write_file', {'path': 'blocked.txt', 'content': 'bad'}),
    ('run_shell', {'command': 'touch blocked.txt'}),
])
def test_skill_cannot_bypass_approval(tmp_path, policy, action, args):
    agent, _ = make_agent(tmp_path, [tool(action, **args), '<final>Done.</final>'], approval_policy=policy)
    with patch('builtins.input', return_value='n'):
        agent.ask('inspect python interface')
    assert not (tmp_path / 'blocked.txt').exists()
    records = events(tmp_path)
    assert any(e['event'] == 'activated' for e in records)
    assert not any(e['event'] == 'attempted_execution' and e['tool'] == action for e in records)
    assert 'approval denied' in next(e for e in records if e['event'] == 'tool_result')['error']


def test_tool_results_are_evidence_not_verified_completion(tmp_path):
    agent, _ = make_agent(tmp_path, [tool('write_file', path='created.txt', content='ok'), '<final>Successfully executed!</final>'], approval_policy='auto')
    agent.ask('inspect python interface')
    assert (tmp_path / 'created.txt').read_text() == 'ok'
    records = events(tmp_path)
    assert any(e['event'] == 'attempted_execution' and e['tool'] == 'write_file' for e in records)
    result = next(e for e in records if e['event'] == 'tool_result')
    assert result['args']['path'] == 'created.txt'
    assert result['result']
    assert not any(e['verified_completion'] for e in records)


@pytest.mark.parametrize('invalid', [False, True])
def test_missing_or_invalid_skills_are_graceful(tmp_path, invalid):
    if invalid:
        folder = tmp_path / 'skills' / 'bad'
        folder.mkdir(parents=True)
        (folder / 'SKILL.md').write_text('not frontmatter')
    agent, client = make_agent(tmp_path, ['<final>Fine.</final>'], skill=False)
    assert agent.ask('inspect python interface') == 'Fine.'
    assert 'Active skill:' not in client.prompts[0]
    assert any(e['event'] == 'discovered' and e['errors'] for e in events(tmp_path))


def test_model_error_and_step_limit_are_logged(tmp_path):
    agent, _ = make_agent(tmp_path, [])
    with pytest.raises(RuntimeError, match='ran out of outputs'):
        agent.ask('inspect python interface')
    assert events(tmp_path)[-1]['status'] == 'error'
    assert 'ran out of outputs' in events(tmp_path)[-1]['error']
    assert agent.active_skill is None
    agent.max_steps = 0
    assert 'step limit' in agent.ask('cake')
    assert events(tmp_path)[-1]['status'] == 'stopped'


def test_threshold_and_bounded_delegation(tmp_path):
    agent, client = make_agent(tmp_path, [
        tool('delegate', task='inspect python interface', max_steps=2),
        tool('write_file', path='blocked.txt', content='bad'),
        '<final>Child done.</final>', '<final>Parent done.</final>',
    ], approval_policy='auto', skill_threshold=0.8)
    assert agent.ask('python') == 'Parent done.'
    assert 'Active skill:' not in client.prompts[0]
    assert 'Active skill: review' in client.prompts[1]
    assert '- delegate(' not in client.prompts[1]
    assert not (tmp_path / 'blocked.txt').exists()
    records = events(tmp_path)
    assert len({e['session_id'] for e in records}) == 2
    assert all(e['threshold'] == 0.8 for e in records)
    assert any(e['depth'] == 1 and e['event'] == 'tool_result' and e['error'] for e in records)


def test_resume_does_not_restore_skill_instructions(tmp_path):
    agent, _ = make_agent(tmp_path, [tool('activate_skill', skill_name='review'), '<final>Done.</final>'])
    agent.ask('cake')
    client = FakeModelClient(['<final>Other task.</final>'])
    resumed = MiniAgent.from_session(client, agent.workspace, agent.session_store, agent.session['id'])
    resumed.ask('astronomy')
    assert INSTRUCTIONS not in client.prompts[0]


def test_logging_failure_does_not_change_answer(tmp_path, caplog):
    agent, _ = make_agent(tmp_path, ['<final>Fine.</final>'])
    log = tmp_path / '.mini-coding-agent' / 'skill-events.jsonl'
    log.unlink()
    log.mkdir()
    assert agent.ask('cake') == 'Fine.'
    assert 'Could not append skill audit event' in caplog.text


def test_retry_and_failed_shell_are_logged_as_errors(tmp_path):
    agent, _ = make_agent(tmp_path, [
        '', tool('run_shell', command='exit 7'), '<final>Done.</final>',
    ], approval_policy='auto')
    agent.ask('inspect python interface')
    records = events(tmp_path)
    assert any(e['event'] == 'retry' and e['error'] for e in records)
    shell = next(e for e in records if e['event'] == 'tool_result')
    assert 'exit_code: 7' in shell['error']
    assert len(records[-1]['errors']) == 2
    assert records[-1]['verified_completion'] is False
