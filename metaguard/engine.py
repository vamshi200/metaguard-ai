"""Deterministic, isolated fault lab. No production or external targets."""
from collections import deque
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from threading import RLock
import random
import time
import uuid
from sklearn.ensemble import IsolationForest
from prometheus_client import CollectorRegistry, Gauge, Counter, Histogram

DEPENDENCIES = {'feed': ('gateway', 'database'), 'chat': ('gateway', 'database'), 'social': ('gateway', 'database')}
TARGETS = (*DEPENDENCIES, 'gateway', 'database')
FAULTS = ('outage', 'latency', 'bad_deploy', 'overload')
PLAYBOOK = {'outage': 'failover', 'latency': 'failover', 'bad_deploy': 'rollback', 'overload': 'scale'}

def utc():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds')

@dataclass
class Sample:
    service: str
    requests: int
    errors: int
    error_rate: float
    p95_ms: float
    saturation: float
    anomaly: bool

class Lab:
    def __init__(self, seed=42):
        self.lock = RLock()
        self.rng = random.Random(seed)
        self.faults = {}
        self.samples = {}
        self.history = deque(maxlen=90)
        self.events = deque(maxlen=150)
        self.incidents = []
        self.tick_count = 0
        self.registry = CollectorRegistry()
        self.rate = Gauge('metaguard_error_rate', 'Simulated request error fraction', ['service'], registry=self.registry)
        self.lat = Gauge('metaguard_p95_ms', 'Simulated p95 latency in milliseconds', ['service'], registry=self.registry)
        self.sat = Gauge('metaguard_saturation', 'Simulated resource utilization fraction', ['service'], registry=self.registry)
        self.anom = Gauge('metaguard_anomaly', 'Anomaly flag', ['service'], registry=self.registry)
        self.requests = Counter('metaguard_simulated_requests_total', 'Synthetic requests', ['service','outcome'], registry=self.registry)
        self.recoveries = Counter('metaguard_recoveries_total', 'Sandbox recovery actions', ['action'], registry=self.registry)
        self.mttr = Histogram('metaguard_recovery_seconds', 'Time from detection to verified recovery', registry=self.registry)
        self.active = Gauge('metaguard_active_incidents', 'Number of unclosed incidents', registry=self.registry)
        baseline_rng = random.Random(17)
        training = [[baseline_rng.uniform(0,.035), baseline_rng.uniform(35,120), baseline_rng.uniform(.15,.65)] for _ in range(500)]
        self.model = IsolationForest(n_estimators=50, contamination=.04, random_state=17, n_jobs=1).fit(training)
        self.tick()

    def event(self, level, message, **details):
        self.events.appendleft({'at':utc(), 'level':level, 'message':message, **details})

    def _sample(self, target):
        n = 100
        e = self.rng.choice([0,0,0,1,2])
        p = self.rng.uniform(50,100)
        s = self.rng.uniform(.25,.55)
        affected = [self.faults.get(target)] + [self.faults.get(d) for d in DEPENDENCIES.get(target, ())]
        for fault in affected:
            if fault == 'outage': e, p, s = max(e, 96), max(p, 1800), max(s,.8)
            elif fault == 'latency': e, p, s = max(e, 22), max(p, 1300), max(s,.75)
            elif fault == 'bad_deploy': e, p, s = max(e, 72), max(p, 620), max(s,.7)
            elif fault == 'overload': e, p, s = max(e, 40), max(p, 950), max(s,.99)
        return n,e,round(p,1),round(s,3)

    def tick(self):
        with self.lock:
            self.tick_count += 1
            for target in TARGETS:
                n,e,p,s = self._sample(target)
                # Require a material excursion to avoid escalating benign statistical outliers.
                anomaly = bool(self.model.predict([[e/n,p,s]])[0] == -1 and (e/n >= .1 or p >= 250 or s >= .85))
                self.samples[target] = Sample(target,n,e,e/n,p,s,anomaly)
                self.rate.labels(target).set(e/n); self.lat.labels(target).set(p); self.sat.labels(target).set(s)
                self.anom.labels(target).set(int(anomaly))
                self.requests.labels(target,'success').inc(n-e); self.requests.labels(target,'error').inc(e)
            affected = [k for k,v in self.samples.items() if v.anomaly]
            current = next((i for i in reversed(self.incidents) if i['status'] != 'resolved'), None)
            if affected and current is None:
                current = {'id':uuid.uuid4().hex[:12], 'status':'open', 'severity':'SEV-1' if len(affected)>=3 else 'SEV-2', 'detected_at':utc(), '_start':time.monotonic(), 'affected':affected, 'actions':[], 'healthy_checks':0, 'resolved_at':None, 'recovery_seconds':None}
                self.incidents.append(current)
                self.event('critical','Incident detected', incident_id=current['id'], affected=affected)
            elif current:
                if affected:
                    current['affected'] = sorted(set(current['affected']) | set(affected))
                    if len(affected)>=3: current['severity']='SEV-1'
                    current['healthy_checks']=0
                    if current['status']=='verifying': current['status']='open'
                elif current['status']=='verifying':
                    current['healthy_checks'] += 1
                    if current['healthy_checks'] >= 3:
                        current.update(status='resolved',resolved_at=utc(),recovery_seconds=round(time.monotonic()-current['_start'],3))
                        self.mttr.observe(current['recovery_seconds'])
                        self.event('info','Recovery verified: three healthy samples',incident_id=current['id'])
            self.active.set(sum(i['status']!='resolved' for i in self.incidents))
            apps = [self.samples[k] for k in DEPENDENCIES]
            self.history.append({'at':utc(),'error_rate':round(sum(a.error_rate for a in apps)/len(apps),4),'p95_ms':max(a.p95_ms for a in apps)})

    def inject(self, target, fault):
        if target not in TARGETS or fault not in FAULTS: raise ValueError('Unknown sandbox target or fault')
        with self.lock:
            if target in self.faults: raise ValueError('Target already has an active fault')
            self.faults[target]=fault
            self.event('warning','Sandbox fault injected', target=target, fault=fault)
            self.tick()
            return self.state()

    def diagnose(self):
        """Rank probable roots from telemetry/topology, not injected fault labels."""
        with self.lock:
            affected={k for k,v in self.samples.items() if v.anomaly}
            candidates=[]
            for k in affected:
                v=self.samples[k]
                downstream=sorted(a for a,deps in DEPENDENCIES.items() if k in deps and a in affected)
                if v.saturation>=.95: hypothesis='overload'
                elif v.error_rate>=.9: hypothesis='outage'
                elif v.error_rate>=.6: hypothesis='bad_deploy'
                else: hypothesis='latency'
                score=round(2*len(downstream)+v.error_rate+min(v.p95_ms/1000,2)+v.saturation,3)
                candidates.append({'target':k,'score':score,'hypothesis':hypothesis,'action':PLAYBOOK[hypothesis], 'evidence':[f'error rate {v.error_rate:.0%}',f'p95 {v.p95_ms:.0f} ms',f'saturation {v.saturation:.0%}',f'downstream impacted: {", ".join(downstream) or "none"}']})
            candidates.sort(key=lambda x:(-x['score'],x['target']))
            # An unhealthy shared dependency can explain downstream symptoms; recommend dependency first.
            return {'candidates':candidates,'recommendation':candidates[0] if candidates else None,'method':'Isolation Forest + topology and telemetry heuristics','note':'Hypotheses, not confirmed causes. Scores are ranking values, not probabilities.'}

    def recover(self, target, action, confirmed):
        if confirmed is not True: raise ValueError('Explicit recovery confirmation required')
        with self.lock:
            if target not in self.faults: raise ValueError('No active sandbox fault for this target')
            fault=self.faults[target]
            if action!=PLAYBOOK[fault]: raise ValueError('Action does not match the simulated fault; no change made')
            current=next((i for i in reversed(self.incidents) if i['status']!='resolved'),None)
            if not current: raise ValueError('No open incident')
            del self.faults[target]
            current['actions'].append({'target':target,'action':action,'at':utc()})
            current.update(status='verifying',healthy_checks=0)
            self.recoveries.labels(action).inc()
            self.event('info','Approved sandbox recovery executed', target=target, action=action, incident_id=current['id'])
            self.tick()
            return self.state()

    def state(self):
        with self.lock:
            return {'mode':'simulation','at':utc(),'ticks':self.tick_count,'services':[asdict(v) for v in self.samples.values()], 'incidents':[{k:v for k,v in i.items() if not k.startswith('_')} for i in reversed(self.incidents[-30:])], 'events':list(self.events),'history':list(self.history),'diagnosis':self.diagnose()}
