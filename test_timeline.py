import subprocess as sp
import tempfile
import threading
import unittest
from pathlib import Path
from day_delete import identity
from drive import BASE, OPTS, probe
from timeline import Segment, clock


class ClipTest(unittest.TestCase):
    def test_screenshot_range(self):
        from dayview import Day
        from datetime import datetime
        parts=[(datetime(2026,12,15),Path(str(i)),0,60) for i in range(115)]
        clips=[Segment(Path('.'),'day',p,(),0,60000) for _,p,_,_ in parts]
        selection=Day(parts,clips).cut(3781693,4687575)
        self.assertEqual(len(selection.pieces),16)
        self.assertEqual(selection.pieces[0].start,1693)
        self.assertEqual(selection.pieces[-1].end,7575)
        self.assertEqual(sum(p.end-p.start for p in selection.pieces),905882)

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
            from dayview import Day, preview_frames
            from datetime import datetime
            from dataclasses import replace
            second=root/'second.mp4'
            sp.run(BASE+['-loglevel','error','-i',str(path),'-an','-c:v','copy',str(second)],
                   check=True,**OPTS)
            day=Day([(datetime(2026,12,15,12),path,0,3),(datetime(2026,12,15,14),second,0,3)],
                    [replace(clip,start=0,end=3000),Segment(root,'day',second,identity(second,root),0,3000)])
            self.assertEqual(day.locate(3000)[2].hour,14)
            selection=day.cut(2400,3600)
            self.assertEqual([(p.start,p.end) for p in selection.pieces],[(2400,3000),(0,600)])
            colors=[]
            for ms,frame in preview_frames(selection,1,threading.Event()):
                colors.append(frame[-3:])
            self.assertGreater(colors[0][2],200)
            self.assertGreater(colors[-1][0],200)
            merged=selection.render(root,threading.Event())
            self.assertAlmostEqual(probe(merged),1.2,delta=.1)
            path.unlink()
            with self.assertRaises((ValueError,OSError)):
                clip.check()


if __name__ == '__main__':
    unittest.main()
