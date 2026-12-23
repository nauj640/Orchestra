import json, random, subprocess, sys, tempfile, unittest, uuid
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'global/skills/orquestar'))
import branches
import mission as m


def git(root, *args):
    subprocess.run(['git', '-C', str(root), '-c', 'user.name=Prueba', '-c', 'user.email=p@example.invalid', *args],
                   check=True, capture_output=True)


def commit(root, name, text, message):
    (root/name).write_text(text, encoding='utf-8')
    git(root, 'add', name)
    git(root, 'commit', '-qm', message)


class Branches(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name).resolve()
        self.server, self.root, self.other = base/'server.git', base/'repo', base/'other'
        subprocess.run(['git', 'init', '-q', '--bare', '-b', 'main', str(self.server)], check=True)
        subprocess.run(['git', 'clone', '-q', str(self.server), str(self.root)], check=True, capture_output=True)
        git(self.root, 'checkout', '-qb', 'main')
        commit(self.root, 'a.txt', 'uno\n', 'Base')
        git(self.root, 'push', '-qu', 'origin', 'main')
        git(self.root, 'checkout', '-qb', 'mejora')
        commit(self.root, 'b.txt', 'dos\n', 'Añade b')
        git(self.root, 'checkout', '-q', 'main')
        normal = patch.object(branches.engines, 'settings', return_value={'active': 'personalizado', 'profiles': {}, 'mode': 'normal', 'undo': None})
        normal.start()
        self.addCleanup(normal.stop)

    def rows(self):
        result = branches.snapshot(self.root)
        return result, {b['name']: b for b in result['branches']}

    def test_compares_each_branch_with_the_default_one(self):
        result, rows = self.rows()
        self.assertEqual((result['base'], result['current']), ('main', 'main'))
        row = rows['mejora']
        self.assertEqual((row['ahead'], row['behind'], row['local'], row['remote']), (1, 0, True, False))
        self.assertEqual(row['files'], [dict(status='A', path='b.txt')])
        self.assertEqual(row['subject'], 'Añade b')
        self.assertTrue(rows['main']['base'] and rows['main']['current'])

    def test_graph_draws_a_merge_in_its_own_lane(self):
        git(self.root, 'merge', '-q', '--no-ff', 'mejora', '-m', 'Une mejora')
        git(self.root, 'tag', '-a', 'v1', '-m', 'v1')
        graph = self.rows()[0]['graph']
        merge, side, first = graph['commits']
        self.assertEqual([c['subject'] for c in graph['commits']], ['Une mejora', 'Añade b', 'Base'])
        self.assertEqual((merge['lane'], side['lane'], first['lane'], graph['width']), (0, 1, 0, 2))
        self.assertEqual(merge['bottom'], [[0, 0, 0], [0, 1, 1]])
        self.assertEqual(sorted(first['top']), [[0, 0, 0], [1, 0, 1]])
        self.assertEqual((merge['color'], side['color'], first['color']), (0, 1, 0))
        self.assertEqual(first['below'], [])
        self.assertTrue(merge['head'])
        self.assertEqual({(r['name'], r['kind']) for r in merge['refs']}, {('main', 'branch'), ('v1', 'tag')})
        self.assertEqual([(r['name'], r['kind']) for r in first['refs']], [('origin/main', 'remote')])
        self.assertEqual(side['refs'][0]['name'], 'mejora')

    def test_a_reused_lane_gets_a_new_color(self):
        commits = [dict(sha=s, parents=p) for s, p in (('a', ['c']), ('b', ['c']), ('c', ['e']), ('d', ['e']), ('e', []))]
        branches.layout(commits)
        self.assertEqual([c['lane'] for c in commits], [0, 1, 0, 1, 0])
        self.assertEqual([c['color'] for c in commits], [0, 1, 0, 2, 0])

    def test_every_line_reaches_its_parent(self):
        random.seed(7)
        for _ in range(300):
            size = random.randint(2, 25)
            commits = [dict(sha=str(i), parents=[str(p) for p in random.sample(range(i+1, size), min(size-i-1, random.choice((1, 1, 1, 2, 3))))])
                       for i in range(size)]
            width = branches.layout(commits)
            for i, commit in enumerate(commits):
                for parent in commit['parents']:
                    end = int(parent)
                    starts = {to for start, to, _ in commit['bottom'] if start == commit['lane']}
                    for row in commits[i+1:end]:
                        starts = {to for start, to, _ in row['bottom'] if start in starts and start != row['lane']}
                    arrives = {to for start, to, _ in commits[end]['top'] if start in starts}
                    self.assertIn(commits[end]['lane'], arrives)
                    self.assertLess(commits[end]['lane'], width)

    def test_graph_puts_unsaved_work_above_its_branch(self):
        (self.root/'a.txt').write_text('cambiado\n', encoding='utf-8')
        commits = self.rows()[0]['graph']['commits']
        self.assertTrue(commits[0]['unsaved'])
        self.assertEqual(commits[0]['parents'], [next(c['sha'] for c in commits if c['head'])])

    def test_files_of_a_commit(self):
        git(self.root, 'merge', '-q', '--no-ff', 'mejora', '-m', 'Une mejora')
        commits = self.rows()[0]['graph']['commits']
        added = dict(files=[dict(status='A', path='b.txt')], file_count=1)
        self.assertEqual(branches.files_of(self.root, commits[0]['sha']), added)
        self.assertEqual(branches.files_of(self.root, commits[-1]['sha'])['files'], [dict(status='A', path='a.txt')])
        for bad in ('HEAD', '--output=x', None, '0' * 40):
            with self.assertRaises(ValueError):
                branches.files_of(self.root, bad)

    def test_shows_unsaved_work_without_touching_it(self):
        (self.root/'a.txt').write_text('cambiado\n', encoding='utf-8')
        (self.root/'nuevo con espacio.txt').write_text('x\n', encoding='utf-8')
        head = (self.root/'.git/HEAD').read_text()
        _, rows = self.rows()
        self.assertEqual(sorted(rows['main']['unsaved']), ['a.txt', 'nuevo con espacio.txt'])
        self.assertEqual((self.root/'.git/HEAD').read_text(), head)
        self.assertEqual((self.root/'a.txt').read_text(encoding='utf-8'), 'cambiado\n')

    def test_worktree_cards_without_registering_it(self):
        git(self.root, 'worktree', 'add', '-q', str(self.other), 'mejora')
        (self.other/'.ai').mkdir()
        task = dict(id='T001', title='Probar', status='FAILED')
        (self.other/'.ai/tareas.json').write_text(json.dumps(dict(tasks=[task])), encoding='utf-8')
        _, rows = self.rows()
        self.assertEqual(Path(rows['mejora']['folder']).resolve(), self.other)
        self.assertEqual(rows['mejora']['cards'], [task])
        self.assertIsNone(rows['main']['folder'])
        (self.other/'.ai/tareas.json').write_text('roto', encoding='utf-8')
        self.assertIsNone(self.rows()[1]['mejora']['cards'])

    def test_worktree_cards_made_by_the_panel(self):
        # Written by the panel itself, not by hand: a new card is a draft until it is approved.
        git(self.root, 'worktree', 'add', '-q', str(self.other), 'mejora')
        with patch.dict('os.environ', {'ORCHESTRA_HOME': str(Path(self.tmp.name).resolve()/'home')}):
            m.home().mkdir(parents=True)
            m.change(dict(op='register', root=str(self.other), name='otra', request=uuid.uuid4().hex))
            project = m.board()['projects'][0]['id']

            def send(op, *ids, **more):
                m.change(dict(op=op, ids=list(ids), project=project, rev=m.snapshot(self.other)['rev'],
                              request=uuid.uuid4().hex, **more))

            send('new', card=dict(title='Probar', agent='implementador', acceptance='Listo', references=[],
                                  depends=[], reads=[], writes=['n.md'], checks=['Existe n.md']))
            draft = self.rows()[1]['mejora']
            self.assertEqual([(c['title'], c['status']) for c in draft['cards']], [('Probar', 'DRAFT')])
            self.assertEqual(draft['card_count'], 1)
            send('approve', draft['cards'][0]['id'])
            self.assertEqual([c['status'] for c in self.rows()[1]['mejora']['cards']], ['PENDING'])

    def test_fetch_brings_remote_branches_and_keeps_the_checkout(self):
        friend = Path(self.tmp.name).resolve()/'friend'
        subprocess.run(['git', 'clone', '-q', str(self.server), str(friend)], check=True, capture_output=True)
        git(friend, 'checkout', '-qb', 'nube')
        commit(friend, 'c.txt', 'tres\n', 'Desde otro equipo')
        git(friend, 'push', '-q', 'origin', 'nube')
        self.assertNotIn('nube', self.rows()[1])
        before = (self.root/'.git/HEAD').read_text()
        branches.fetch(self.root)
        result, rows = self.rows()
        self.assertEqual((rows['nube']['local'], rows['nube']['remote'], rows['nube']['ahead']), (False, True, 1))
        self.assertIsNotNone(result['fetched'])
        self.assertEqual((self.root/'.git/HEAD').read_text(), before)
        self.assertFalse((self.root/'c.txt').exists())

    def test_private_profile_does_not_connect(self):
        with patch.object(branches.engines, 'settings', return_value={'active': 'privado', 'mode': 'normal'}):
            with self.assertRaisesRegex(ValueError, 'privado'):
                branches.fetch(self.root)

    def test_panel_action(self):
        with patch.dict('os.environ', {'ORCHESTRA_HOME': str(Path(self.tmp.name).resolve()/'home')}):
            m.home().mkdir(parents=True)
            m.change(dict(op='register', root=str(self.root), name='repo', request=uuid.uuid4().hex))
            project = m.board()['projects'][0]['id']
            names = [b['name'] for b in m.web_action(dict(project=project, op='branches'))['branches']]
            self.assertEqual(names, ['main', 'mejora'])
            with self.assertRaises(ValueError):
                m.web_action(dict(project=project, op='branches-fetch'))


if __name__ == '__main__':
    unittest.main()
