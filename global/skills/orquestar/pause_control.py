"""Global process controls. Only suspend and resume processes we own."""
import os
import subprocess
import sys
import threading
import time
from mission_state import home

def frozen():
    return (home()/'freeze-running').is_file()

def reconcile(worker):
    if not worker.get('can_pause') or worker.get('request'):
        return
    if frozen() and worker['phase']=='active':
        worker['global_pause']=True
        worker['request']='suspend'
    elif not frozen() and worker.get('global_pause') and worker['phase']=='paused':
        worker.pop('global_pause')
        worker['request']='continue'

class Probe:
    def __init__(self):
        self.lock=threading.Lock()
        self.row={}

    def snapshot(self):
        with self.lock:
            return dict(self.row)

    def start(self,control):
        with self.lock:
            if self.row.get('phase') not in (None,'done','stopped','error') or frozen():
                raise ValueError('Prueba activa o ejecución en pausa')
            self.row=dict(phase='reserved',seconds=0,can_pause=False)
            self.thread=threading.Thread(target=self.run,args=(control,),daemon=True)
            self.thread.start()

    def close(self):
        self.request('stop')
        thread=getattr(self,'thread',None)
        if thread:thread.join(2)

    def request(self,op):
        with self.lock:
            w=self.row
            if op=='stop':
                if w.get('phase') not in (None,'done','stopped','error'):w['request']=op
                return
            if (not w.get('can_pause') or w.get('request') or frozen() or
                    (op,w['phase']) not in [('suspend','active'),('continue','paused')]):
                raise ValueError('Control de prueba no disponible')
            w['request']=op

    def run(self,control):
        group=proc=None
        try:
            start=subprocess.Popen
            if os.name=='nt':
                from windows_job import Job
                group=Job()
                start=group.start
            proc=start([sys.executable,'-I','-S','-c','import time\nfor _ in range(600): time.sleep(0.1)'],
                       stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                       start_new_session=os.name=='posix')
            with self.lock:
                w=self.row
                w.update(phase='active',can_pause=group.can_pause if group else sys.platform.startswith('linux'))
            elapsed=0.0
            tick=time.monotonic()
            while proc.poll() is None:
                time.sleep(.1)
                with self.lock:
                    if proc.poll() is not None:break
                    now=time.monotonic()
                    if w['phase']=='active':elapsed+=now-tick
                    tick=now
                    w['seconds']=min(59,int(elapsed))
                    reconcile(w)
                    control(proc,w,group)
            with self.lock:
                w.update(phase='done' if proc.returncode==0 else 'stopped')
                if proc.returncode==0:w['seconds']=60
        except Exception as exc:
            with self.lock:self.row.update(phase='error',error=str(exc)[:160])
        finally:
            if group:group.close()
            if proc and proc.poll() is None:
                proc.kill()
                proc.wait()

probe=Probe()
