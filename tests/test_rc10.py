"""Audit contract and interval arithmetic, with no external service calls."""
import csv,io,json,sys,unittest,zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'global/skills/orquestar'))
import audit_report as a

def at(i):
    return '2026-01-01T10:00:%02d+00:00'%i

def event(name,i,**kw):
    return dict(at=at(i),event=name,**kw)

def attempt(*pairs):
    return dict(at=at(0),end=at(59),segments=[[at(i),at(j)] for i,j in pairs])

class Audit(unittest.TestCase):
    def test_triple_and_gaps(self):
        p=a.parallel([{'attempts':[attempt((1,9)),attempt((2,6)),attempt((4,8)),attempt((10,12))]}])
        self.assertEqual((p['peak'],p['overlap_s'],p['process_s'],p['active_s']),(3,6,18,10))
        self.assertEqual(p['reduction_pct'],44.44)
    def test_adjacent_unknown_and_invalid(self):
        p=a.parallel([{'attempts':[attempt((0,5)),attempt((5,8)),attempt(),attempt((9,3)),attempt((1,8),(3,10))]}])
        self.assertEqual((p['peak'],p['overlap_s'],p['excluded']),(1,0,3))
        self.assertIsNone(a.parallel([])['peak'])
    def test_pause_until_stop(self):
        t=dict(history=[event('start',0),event('started',1),event('pause',3),event('resume',6),
                        event('pause',9),event('FAILED',15)])
        r=a.events(t)
        self.assertEqual(r[0]['segments'],[[at(1),at(3)],[at(6),at(9)]])
        self.assertEqual(a.parallel([dict(attempts=r)])['process_s'],5)
    def test_privacy_files_cost_and_retry(self):
        receipt=dict(summary='private text',checks=[dict(name='QA',exit_code=1,evidence='=unsafe')],
                     usage={'actual':{'inputTokens':2},'another':{'outputTokens':4}},requested_model='auto',
                     cost_usd=.01,issues=[dict(id='A',text='private detail',level='blocking')],verdict='Rechazado',
                     changes=[dict(path='private.md',action='Modificado')],written=['private.md'])
        task=dict(agent='code-reviewer',id='B',status='RUNNING',checks=['QA'],references=['A'],history=[
            event('start',0),event('started',1),event('FAILED',4,receipt=receipt),event('retry',5,reason='private reason'),
            event('start',6,requested_model='sonnet')])
        def export(detail):
            b=a.archive(a.collect({'B':task},{},detail))
            with zipfile.ZipFile(io.BytesIO(b)) as z:
                self.assertIsNone(z.testzip())
                return {n:z.read(n).decode('utf-8-sig') for n in z.namelist()}
        limited=export(False)
        self.assertNotIn('private',str(limited))
        full=export(True)
        self.assertIn('private detail',full['QA.md'])
        self.assertIn('private reason',full['RESULTADOS.md'])
        self.assertIn('private.md',full['RESULTADOS.md'])
        self.assertIn("'=unsafe",full['comprobaciones.csv'])
        self.assertEqual(len(list(csv.DictReader(io.StringIO(full['intentos.csv']),delimiter=';'))),2)
        self.assertEqual(len(list(csv.DictReader(io.StringIO(full['tareas.csv']),delimiter=';'))),3)
        rows=json.loads(full['metricas.json'])['tasks'][0]['attempts']
        self.assertEqual(rows[1]['requested_model'],'sonnet')
        self.assertEqual(rows[0]['cost_usd'],.01)
        self.assertNotIn('cost_usd',rows[1])
    def test_real_interval_scale(self):
        def row(a,b):
            return dict(at=a,end=b,segments=[[a,b]])
        r=a.parallel([dict(attempts=[row('2026-12-21T17:25:35.525894Z','2026-12-21T17:25:42.451979Z'),
                                      row('2026-12-21T17:25:35.533436Z','2026-12-21T17:25:41.241110Z')])])
        self.assertEqual((r['overlap_s'],r['reduction_pct']),(5.707674,45.18))
    def test_release_version(self):
        version=(Path(__file__).resolve().parents[1]/'VERSION').read_text(encoding='utf8').strip()
        self.assertEqual(a.environment()['orchestra'],version)

    def test_old_qa_quote_without_reclassifying(self):
        t=dict(agent='code-reviewer')
        r=dict(status='DONE',summary='QA independiente · Veredicto: aprobado, sin bloqueos. Observación en README.')
        self.assertEqual(a.qa_label(t,r),'Texto histórico · aprobado, sin bloqueos')
        self.assertNotIn('verdict',r)
        self.assertIsNone(a.qa_label(t,dict(status='DONE')))
        self.assertEqual(a.qa_label(t,dict(r,verdict='Con observaciones')),'Con observaciones')
