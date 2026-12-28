import hashlib
import io
import os
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from urllib.error import HTTPError, URLError
from styleweave import config, language, updates

BODY = '# Patch notes\r\n\r\n## English\r\n\r\n- Hello\r\n\r\n## Français\r\n\r\n- Bonjour\r\n\r\n## Deutsch\r\n\r\n- Hallo\r\n\r\n## Download · Téléchargement\r\n\r\n- File\r\n'
DATA = b'new program' * 1000


def release(tag, **k):
    names = (f'{updates.NAME}.exe', f'{updates.NAME}-x86_64.AppImage', f'{updates.NAME}.flatpak')
    return dict(tag_name=tag, draft=False, body=BODY, assets=[dict(name=n, size=len(DATA), digest='sha256:' + hashlib.sha256(DATA).hexdigest()) for n in names]) | k


class Job:
    """Stands for the background work: says where it is, and may be cancelled."""
    fraction = 0.; stop = False
    def __call__(self, t):
        if self.stop: raise InterruptedError


class Updates(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.folder = Path(d.name)
        for k, v in dict(BASE=self.folder, SETTINGS=self.folder / 'settings.json').items(): p = patch.object(config, k, v); p.start(); self.addCleanup(p.stop)
        self.addCleanup(language.choose, language.code()); language.choose('en')

    def test_order_of_the_versions(self):
        l = ['0.1.0-alpha.2', '0.1.0-alpha.10', '0.1.0-beta.1', '0.1.0-rc.1', '0.1.0', '0.1.1-alpha.1', '1.0.0-beta.9', '1.0.0-beta.10', '1.0.0']
        self.assertEqual(sorted(reversed(l), key=updates.version_key), l); self.assertEqual(updates.version_key('v' + l[0]), updates.version_key(l[0]))
        for v in ('1.0.0-beta.7-neolithe', 'nightly', '', None): self.assertIsNone(updates.version_key(v))
        self.assertIsNotNone(updates.version_key(config.VERSION))

    def test_newest(self):
        l = [release('v1.0.0-beta.9'), release('v1.0.0-beta.10'), release('v1.0.0-beta.11', draft=True), release('test')]
        self.assertEqual(updates.newest(l, '1.0.0-beta.8')['version'], '1.0.0-beta.10'); self.assertIsNone(updates.newest(l, '1.0.0-beta.10')); self.assertIsNone(updates.newest(l, '1.0.0')); self.assertIsNone(updates.newest([]))

    def test_notes_in_the_language_of_the_interface(self):
        for l, t in (('fr', '- Bonjour'), ('de', '- Hallo'), ('en', '- Hello')): language.choose(l); self.assertEqual(updates.patch_notes(BODY), t)
        language.choose('fr'); self.assertEqual(updates.patch_notes('## English\n\n- Only'), '- Only'); self.assertEqual(updates.patch_notes(None), '')

    def test_file_of_the_program_in_use(self):
        new = lambda **k: updates.newest([release('v9.0.0', **k)])['file']
        self.assertIsNone(new())       # source code: the page is opened
        with patch.object(updates, 'file_name', lambda: f'{updates.NAME}.exe'):
            self.assertEqual(new()['url'], f'https://github.com/Rootcaster/{updates.NAME}/releases/download/v9.0.0/{updates.NAME}.exe')
            self.assertIsNone(new(assets=[dict(name=f'{updates.NAME}.exe', size=5, digest=None)]))       # no checksum
        with patch.object(updates.sys, 'frozen', True, create=True), patch.object(updates, 'in_flatpak', lambda: True): self.assertEqual(updates.file_name(), '')

    def test_once_a_day(self):
        with patch.object(updates, 'in_flatpak', lambda: False):
            self.assertTrue(updates.is_due(1e9)); config.write_data(update_check=1e9); self.assertFalse(updates.is_due(1e9 + 3600)); self.assertTrue(updates.is_due(1e9 + 90000)); self.assertTrue(updates.is_due(1e9 - 60))
            config.write_data(updates=False); self.assertFalse(updates.is_due(1e9 + 90000))
        config.write_data(updates=True)
        with patch.object(updates, 'in_flatpak', lambda: True): self.assertFalse(updates.is_due(2e9))

    def test_download(self):
        with patch.object(updates, 'file_name', lambda: f'{updates.NAME}-x86_64.AppImage'): d = updates.newest([release('v9.0.0')])
        out = self.folder / 'downloads'; get = lambda data=DATA, job=None: patch.object(updates, '_open', lambda url: io.BytesIO(data))
        with get(): f = updates.download(d, out, Job())
        self.assertEqual(f.name, f'{updates.NAME}-x86_64-9.0.0.AppImage'); self.assertEqual(f.read_bytes(), DATA); self.assertTrue(os.name == 'nt' or os.access(f, os.X_OK))
        with patch.object(updates, '_open', Mock(side_effect=AssertionError)): self.assertEqual(updates.download(d, out, Job()), f)       # already there
        f.write_bytes(b'mine')
        with get(): g = updates.download(d, out, Job())
        self.assertNotEqual(g, f); self.assertEqual(f.read_bytes(), b'mine'); g.unlink()       # an existing file is kept
        job = Job(); job.stop = True
        for data, j, error in ((DATA[:-1], Job(), ValueError), (DATA + b'x', Job(), ValueError), (b'x' * len(DATA), Job(), ValueError), (DATA, job, InterruptedError)):
            with get(data), self.assertRaises(error): updates.download(d, out, j)
        self.assertEqual(list(out.iterdir()), [f])       # nothing half written is left

    def test_file_that_arrives_during_the_download(self):
        with patch.object(updates, 'file_name', lambda: f'{updates.NAME}-x86_64.AppImage'): d = updates.newest([release('v9.0.0')])
        out = self.folder / 'downloads'; out.mkdir(); f = out / f'{updates.NAME}-x86_64-9.0.0.AppImage'; half = out / (f.name + '.part'); half.write_bytes(b'other window')
        def arrives(data):
            def job(t): f.write_bytes(data)
            return job
        with patch.object(updates, '_open', lambda url: io.BytesIO(DATA)):
            g = updates.download(d, out, arrives(b'mine')); self.assertEqual((f.read_bytes(), g.read_bytes()), (b'mine', DATA)); self.assertNotEqual(g, f); self.assertTrue(os.name == 'nt' or os.access(g, os.X_OK)); g.unlink(); f.unlink()
            self.assertEqual(updates.download(d, out, arrives(DATA)), f)       # the same version, from another window
        self.assertEqual(half.read_bytes(), b'other window'); self.assertEqual(sorted(out.iterdir()), sorted([f, half]))
        f.unlink()
        with patch.object(updates, '_open', lambda url: io.BytesIO(DATA)), patch.object(updates.os, 'replace', Mock(side_effect=OSError)), self.assertRaises(OSError): updates.download(d, out, Job())
        for e in (URLError('cut'), TimeoutError(), ConnectionResetError()):
            with patch.object(updates, '_open', Mock(side_effect=e)), self.assertRaisesRegex(ValueError, 'stopped'): updates.download(d, out, Job())
        self.assertEqual(list(out.iterdir()), [half])

    def test_without_internet(self):
        with patch.object(updates, 'urlopen', Mock(side_effect=OSError('no network'))), self.assertRaisesRegex(ValueError, 'internet connection, then'): updates.look()

    def test_too_many_requests(self):
        now = updates.time.time(); at = lambda t: updates.time.strftime('%H:%M', updates.time.localtime(t + 60))
        def said(code, **k):
            with patch.object(updates, 'urlopen', Mock(side_effect=HTTPError('u', code, 'no', {a.replace('_', '-'): b for a, b in k.items()}, None))), patch.object(updates.time, 'time', lambda: now), self.assertRaises(ValueError) as e: updates.look()
            return str(e.exception)
        for code, k, t in ((403, dict(X_RateLimit_Remaining='0', X_RateLimit_Reset=str(int(now) + 600)), int(now) + 600), (429, dict(Retry_After='120'), now + 120), (429, {}, now + 3600), (403, dict(X_RateLimit_Remaining='0', X_RateLimit_Reset='99999999999'), now + 3600)):
            self.assertIn('too many requests', said(code, **k)); self.assertTrue(said(code, **k).endswith(at(t) + '.'), said(code, **k))
        for code in (403, 404, 500): self.assertIn('did not answer', said(code))

    @unittest.skipUnless(os.getenv('QT_QPA_PLATFORM') == 'offscreen', 'offscreen Qt')
    def test_window(self):
        from styleweave import interface as ui
        app = ui.QApplication.instance() or ui.application('en'); w = ui.MainWindow(); w.show(); w.go_to(w.p_home); shown = []; new = updates.newest([release('v9.0.0')])
        answer = lambda r: patch.object(ui.QDialog, 'exec', lambda D: shown.append(D) or r)
        with answer(ui.QDialog.Rejected), patch.object(ui.QMessageBox, 'exec', lambda b: shown.append(b)):
            w._update_read(ValueError('no network'), False); w._update_read(None, False); self.assertEqual(shown, [])       # by itself: silent unless there is something new
            w._update_read(ValueError('no network'), True); w._update_read(None, True); self.assertEqual(len(shown), 2)
            w.go_to(w.p_outfit); w._update_read(new, False); self.assertEqual(len(shown), 2)       # never over an outfit
            w.go_to(w.p_home); w.offer_update(); self.assertEqual(len(shown), 3); w.offer_update(); self.assertEqual(len(shown), 3)
            next(b for b in shown[2].findChildren(ui.QPushButton) if b.text() == ui.txt('Skip this version')).click(); w._update_read(new, False); self.assertEqual(len(shown), 3); w._update_read(new, True); self.assertEqual(len(shown), 4)
        with answer(ui.QDialog.Accepted), patch.object(ui.QDesktopServices, 'openUrl') as page: w._update_read(new, True); self.assertEqual(page.call_args[0][0].toString(), new['page'])
        started = []
        with patch.object(ui.threading, 'Thread', lambda target, daemon: SimpleNamespace(start=lambda: started.append(daemon))), patch.object(updates, 'in_flatpak', lambda: False): w.b_update.click()
        self.assertEqual(started, [True]); self.assertFalse(w.b_update.isEnabled()); w.close()


if __name__ == '__main__': unittest.main()
