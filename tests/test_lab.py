import pytest
from fastapi.testclient import TestClient
from metaguard.engine import Lab, PLAYBOOK
from metaguard.app import create_app

@pytest.fixture
def lab(): return Lab(seed=42)

def test_healthy(lab):
    for _ in range(5): lab.tick()
    assert not lab.state()['incidents']
    assert lab.diagnose()['recommendation'] is None

@pytest.mark.parametrize('fault,action', PLAYBOOK.items())
def test_shared_dependency_detection_and_recovery(lab,fault,action):
    s=lab.inject('gateway',fault)
    assert s['incidents'][0]['severity']=='SEV-1'
    assert set(s['incidents'][0]['affected'])=={'feed','chat','social','gateway'}
    r=s['diagnosis']['recommendation']
    assert (r['target'],r['hypothesis'],r['action'])==('gateway',fault,action)
    s=lab.recover('gateway',action,True)
    assert s['incidents'][0]['status']=='verifying'
    lab.tick(); lab.tick()
    assert lab.state()['incidents'][0]['status']=='resolved'
    assert lab.state()['incidents'][0]['recovery_seconds']>=0

def test_guardrails(lab):
    lab.inject('feed','bad_deploy')
    with pytest.raises(ValueError): lab.recover('feed','rollback',False)
    with pytest.raises(ValueError): lab.recover('feed','scale',True)
    with pytest.raises(ValueError): lab.inject('feed','latency')
    with pytest.raises(ValueError): lab.inject('outside','outage')
    assert lab.faults=={'feed':'bad_deploy'}

def test_multiple_faults(lab):
    lab.inject('gateway','outage'); lab.inject('database','overload')
    lab.recover('gateway','failover',True)
    assert lab.state()['incidents'][0]['status']=='open'
    lab.recover('database','scale',True)
    lab.tick(); lab.tick()
    assert lab.state()['incidents'][0]['status']=='resolved'

def test_api(lab):
    with TestClient(create_app(lab,interval=100)) as c:
        assert c.get('/').status_code==200
        assert c.get('/static/app.js').status_code==200
        assert c.get('/healthz').json()['mode']=='simulation'
        assert c.get('/api/state').json()['mode']=='simulation'
        assert c.post('/api/faults',json={'target':'https://external.invalid','fault':'outage'}).status_code==422
        assert c.post('/api/faults',json={'target':'database','fault':'outage'}).status_code==200
        assert c.get('/api/diagnosis').json()['recommendation']['target']=='database'
        assert c.post('/api/recovery',json={'target':'database','action':'failover','confirmed':False}).status_code==409
        assert c.post('/api/recovery',json={'target':'database','action':'failover','confirmed':'true'}).status_code==422
        assert c.post('/api/recovery',json={'target':'database','action':'failover','confirmed':True}).status_code==200
        assert 'metaguard_error_rate' in c.get('/metrics').text
        assert c.get('/demo/unknown').status_code==404
