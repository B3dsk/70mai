import unittest
from unittest.mock import patch
from app import DayDrive

class DesktopTest(unittest.TestCase):
    def test_ui(self):
        app=DayDrive()
        try:
            app.update()
            self.assertEqual(app.length.get(), '120 s')
            self.assertEqual(str(app.go['state']), 'disabled')
            with patch('app.filedialog.askdirectory', return_value=''):
                app.choose()
                self.assertFalse(app.days)
        finally:
            app.destroy()

if __name__ == '__main__':
    unittest.main()