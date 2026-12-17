import unittest
from unittest.mock import patch
from app import DayDrive

class DesktopTest(unittest.TestCase):
    def test_ui(self):
        app=DayDrive()
        try:
            app.update()
            self.assertEqual((app.logo.width(), app.logo.height()), (48, 48))
            from pathlib import Path
            from datetime import datetime
            app.source=Path.cwd()
            app.days={'2026-12-15':[(datetime(2026,12,15),Path('video'),0,6902)]}
            app.table.insert('',0,iid='2026-12-15',values=('15.12.2026',))
            app.table.selection_set('2026-12-15')
            app.update()
            app.controls()
            self.assertIn('10:00',app.note.get())
            self.assertEqual(str(app.delete['state']),'normal')
            app.exported.add((app.source,'2026-12-15'))
            app.controls()
            self.assertEqual(str(app.delete['state']),'disabled')
            app.hide_day()
            app.update()
            self.assertEqual(app.length.get(), '600 s')
            self.assertEqual(str(app.go['state']), 'disabled')
            with patch('app.filedialog.askdirectory', return_value=''):
                app.choose()
                self.assertFalse(app.table.get_children())
        finally:
            app.destroy()

if __name__ == '__main__':
    unittest.main()
