from contextlib import asynccontextmanager
import asyncio
import os
from pathlib import Path
from typing import Literal
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, Response, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, StrictBool
from prometheus_client import generate_latest, CONTENT_TYPE_LATEST
from .engine import Lab, TARGETS, FAULTS

class Injection(BaseModel):
    target: Literal['feed','chat','social','gateway','database']
    fault: Literal['outage','latency','bad_deploy','overload']
class Recovery(BaseModel):
    target: Literal['feed','chat','social','gateway','database']
    action: Literal['failover','rollback','scale']
    confirmed: StrictBool

STATIC = Path(__file__).parent/'static'

def create_app(lab=None, interval=2.0):
    lab = lab or Lab()
    @asynccontextmanager
    async def lifespan(app):
        async def loop():
            while True:
                await asyncio.sleep(interval)
                await asyncio.to_thread(lab.tick)
        task = asyncio.create_task(loop())
        try: yield
        finally:
            task.cancel()
            try: await task
            except asyncio.CancelledError: pass
    app=FastAPI(title='MetaGuard AI – independent sandbox',version='1.0.0',lifespan=lifespan)
    app.state.lab=lab
    app.mount('/static',StaticFiles(directory=STATIC),name='static')
    @app.get('/',include_in_schema=False)
    def index(): return FileResponse(STATIC/'index.html')
    @app.get('/healthz')
    def health(): return {'status':'ok','mode':'simulation'}
    @app.get('/api/state')
    def state(): return lab.state()
    @app.get('/api/diagnosis')
    def diagnose(): return lab.diagnose()
    @app.get('/api/config')
    def config(): return {'targets':TARGETS,'faults':FAULTS,'sample_interval_seconds':interval}
    @app.post('/api/faults')
    def inject(body:Injection):
        try: return lab.inject(body.target,body.fault)
        except ValueError as exc: raise HTTPException(409,str(exc)) from exc
    @app.post('/api/recovery')
    def recover(body:Recovery):
        try: return lab.recover(body.target,body.action,body.confirmed)
        except ValueError as exc: raise HTTPException(409,str(exc)) from exc
    @app.get('/metrics',include_in_schema=False)
    def metrics(): return Response(generate_latest(lab.registry),headers={'Content-Type':CONTENT_TYPE_LATEST})
    @app.get('/demo/{service}')
    def demo(service: str):
        if service not in ('feed','chat','social'): raise HTTPException(404,'Unknown service')
        with lab.lock:
            sample=lab.samples[service]
            failed=lab.rng.random()<sample.error_rate
            return JSONResponse({'service':service,'mode':'simulation','status':'unavailable' if failed else 'ok','modeled_p95_ms':sample.p95_ms},status_code=503 if failed else 200)
    if os.getenv("METAGUARD_TRACING") == "1":
        from .tracing import enable_tracing
        enable_tracing(app)
    return app

app=create_app(interval=float(os.getenv('METAGUARD_INTERVAL','2')))
