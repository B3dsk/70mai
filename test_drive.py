from drive import *
import unittest


class TestDay(unittest.TestCase):
    def test_midnight(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            folder = root / 'Normal' / 'Front'
            folder.mkdir(parents=True)
            hidden = folder.parent / '.s_Front'
            hidden.mkdir()
            (hidden/'NO20261214-235959-000001F.MP4').touch()
            path = folder / 'NO20261214-235959-000001F.MP4'
            sp.run(BASE + ['-v','error','-f','lavfi','-i','color=red:s=320x180:r=30:d=1',
                   '-f','lavfi','-i','color=blue:s=320x180:r=30:d=1',
                   '-filter_complex','[0:v][1:v]concat=n=2:v=1:a=0','-c:v','libx264',str(path)],check=True)
            (folder/'unknown.mp4').touch()
            (root/'Photo').mkdir()
            (root/'Photo'/'other.mp4').touch()
            days, skipped = scan(root, lambda x: None)
            self.assertEqual(len(skipped), 1)
            self.assertEqual([str(x) for x in days], ['2026-12-14','2026-12-15'])
            for i, parts in enumerate(days.values()):
                self.assertEqual(parts[0][2:], (i,1))
                target = root/f'{i}.mp4'
                export(parts,target,0.5,lambda x:None,320,180)
                self.assertAlmostEqual(probe(target),0.5,places=1)
                raw = sp.check_output(BASE+['-v','error','-i',str(target),'-vf','scale=1:1','-pix_fmt','rgb24','-f','rawvideo','-'])
                self.assertEqual(len(raw),45)
                self.assertTrue(all(c>200 for c in raw[i*2::3]))
            self.assertTrue(path.exists())

    def test_order(self):
        self.assertEqual(stamp(Path('NO20261215-134324-000069F.MP4')),datetime(2026,12,15,13,43,24))
        self.assertEqual(len(list(split(None,datetime(2026,12,14,23,59),60))),1)

if __name__ == '__main__':
    unittest.main()
