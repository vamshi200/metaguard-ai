import pytest
from metaguard.engine import Lab

def test_graph_no_llm():
    pytest.importorskip('langgraph')
    from metaguard.ai import create_graph
    lab=Lab(); lab.inject('gateway','outage')
    result=create_graph().invoke({'diagnosis':lab.diagnose()})
    assert 'gateway' in result['summary'] and 'approval' in result['summary']
    assert lab.faults=={'gateway':'outage'}
