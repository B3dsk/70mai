import subprocess as sp
import tempfile
import threading
import unittest
from pathlib import Path
from day_delete import identity
from drive import BASE, OPTS, probe
from timeline import Segment, clock


class ClipTest(unittest.TestCase):
    def test_range(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            path = root / 'kamera 01.mp4'
            sp.run(BASE + ['-loglevel','error','-f','lavfi','-i','color=red:s=320x180:d=1',
                '-f','lavfi','-i','color=blue:s=320x180:d=2','-f','lavfi','-i','sine=d=3',
                '-filter_complex','[0:v][1:v]concat=n=2:v=1:a=0[v]','-map','[v]','-map','2:a',
                '-c:v','libx264','-c:a','aac',str(path)],check=True,**OPTS)
            clip = Segment(root,'day',path,identity(path,root),1200,2200)
            self.assertEqual(clock(clip.start),'00:00:01.200')
            self.assertTrue(clip.frame(1200).startswith(b'\x89PNG'))
            out = clip.render(root,threading.Event())
            self.assertAlmostEqual(probe(out),1,delta=.06)
            result=sp.run(BASE+['-i',str(out),'-frames:v','1','-vf','scale=1:1',
                               '-pix_fmt','rgb24','-f','rawvideo','pipe:1'],
                          capture_output=True,check=True,**OPTS)
            self.assertIn(b'Audio:',result.stderr)
            self.assertGreater(result.stdout[2],200)
            clip.check()
            path.unlink()
            with self.assertRaises((ValueError,OSError)):
                clip.check()


if __name__ == '__main__':
    unittest.main()
