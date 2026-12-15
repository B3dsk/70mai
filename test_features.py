from drive import *
from day_delete import plan, remove, snapshot
from situations import detect,render_event,window
from tempfile import TemporaryDirectory
import unittest


def report(s):
    pass


class TestFeatures(unittest.TestCase):
    def test_delete(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            days=defaultdict(list)
            for name in ['120000','120002','235959']:
                p=root/('NO20261215-'+name+'-000001F.MP4')
                p.write_bytes(b'abc')
                for day,part in split(p,stamp(p),2):
                    days[str(day)].append(part)
            records=snapshot(days,root)
            files,held=plan(days,'2026-12-15',records)
            self.assertEqual(len(files),2)
            self.assertEqual(held,{p})
            edited=list(files)[1]
            edited.write_bytes(b'updated')
            ok,errors=remove(files,root,report)
            self.assertEqual(len(ok),1)
            self.assertEqual(len(errors),1)
            self.assertTrue(p.exists() and edited.exists())
            self.assertFalse(plan(days,'2026-12-16',records)[0])

    def test_motion(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            p=root/'NO20261215-134324-000069F.MP4'
            import numpy as np
            data=np.random.default_rng(42).integers(0,255,(108,192),dtype=np.uint8)
            frames=b''.join(np.roll(data,8 if i>=6 else 0,axis=0).tobytes() for i in range(12))
            sp.run(BASE+['-loglevel','error','-f','rawvideo','-pix_fmt','gray','-s','192x108','-r','6','-i','pipe:0','-c:v','libx264','-pix_fmt','yuv420p',str(p)],input=frames,check=True)
            parts=[(stamp(p),p,0,2)]
            hits=detect(parts,report)
            self.assertTrue(hits)
            self.assertIn('otras',hits[0][1])
            self.assertEqual(len(window(parts+[(stamp(p)+timedelta(seconds=5),root/'missing',0,2)],hits[0])),1)
            target=root/'clip.mp4'
            render_event(parts,hits[0],target,report)
            self.assertAlmostEqual(probe(target),6,delta=0.15)
            export(parts,root/'preview.mp4',600,report,640,360)
            self.assertAlmostEqual(probe(root/'preview.mp4'),2,delta=0.1)
            self.assertTrue(p.exists())
            self.assertEqual(detect([(stamp(p),p,0,0.8)],report),[])


if __name__=='__main__':
    unittest.main()
