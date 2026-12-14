"""Optional read-only LangGraph analysis, with opt-in local LLM narration.
Never calls a recovery endpoint; all model output is treated as untrusted text.
"""
import argparse
import json
from typing import TypedDict
from .engine import Lab

class IncidentState(TypedDict, total=False):
    diagnosis: dict
    summary: str
    llm_url: str
    model: str


def create_graph():
    from langgraph.graph import StateGraph, START, END
    def summarize(state):
        r=state['diagnosis']['recommendation']
        if not r: return {'summary':'No material anomaly detected.'}
        return {'summary':f"Hypothesis: {r['hypothesis']} at {r['target']}. Evidence: {'; '.join(r['evidence'])}. Suggested sandbox action: {r['action']}; requires operator approval."}
    def narrate(state):
        if not state.get('llm_url'): return {}
        import httpx
        from urllib.parse import urlparse
        url=state['llm_url']; parsed=urlparse(url)
        if parsed.scheme!='http' or parsed.hostname not in ('localhost','127.0.0.1','::1') or parsed.username or parsed.password:
            raise ValueError('Optional LLM URL must be an explicit local HTTP endpoint')
        prompt='Summarize the following synthetic incident evidence in 3 sentences. Distinguish hypotheses from confirmed facts. Do not issue commands or claim a fix. Evidence: '+json.dumps(state['diagnosis'])
        try:
            with httpx.Client(timeout=20,trust_env=False,follow_redirects=False) as client:
                response=client.post(url,json={'model':state['model'],'messages':[{'role':'user','content':prompt}],'temperature':0.1})
                response.raise_for_status()
                message=response.json()['choices'][0]['message']['content']
                return {'summary':state['summary']+'\n\nOptional LLM commentary (unverified): '+str(message)[:2000]}
        except (httpx.HTTPError,KeyError,IndexError,TypeError,ValueError):
            return {'summary':state['summary']+'\n\nOptional LLM unavailable; deterministic analysis retained.'}
    g=StateGraph(IncidentState)
    g.add_node('summarize',summarize); g.add_node('narrate',narrate)
    g.add_edge(START,'summarize'); g.add_edge('summarize','narrate'); g.add_edge('narrate',END)
    return g.compile()

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--llm-url',default='',help='Explicit local OpenAI-compatible chat completions URL')
    p.add_argument('--model',default='qwen3:8b')
    a=p.parse_args()
    lab=Lab(); lab.inject('gateway','outage')
    print(create_graph().invoke({'diagnosis':lab.diagnose(),'llm_url':a.llm_url,'model':a.model})['summary'])
