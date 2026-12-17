import unittest
from unittest.mock import patch
from app import DayDrive

class DesktopTest(unittest.TestCase):
    def test_ui(self):
        app=DayDrive()
        try:
            app.update()
            self.assertEqual((app.logo.width(), app.logo.height()), (48, 48))
            from tkinter import ttk
            self.assertTrue(app.editor.instate(['disabled']))
            self.assertEqual(app.editor['text'], 'Časová os')
            self.assertGreater(app.editor.winfo_width(), 130)
            self.assertGreater(app.editor.winfo_height(), app.browse.winfo_height())
            style = ttk.Style(app)
            self.assertEqual(style.lookup(app.editor['style'], 'foreground', ('disabled',)), '#163d50')
            self.assertIn('časovú os', app.path.get())
            from pathlib import Path
            from datetime import datetime
            app.source=Path.cwd()
            app.days={'2026-12-15':[(datetime(2026,12,15),Path('video'),0,6902)]}
            app.table.insert('',0,iid='2026-12-15',values=('15.12.2026',))
            app.table.selection_set('2026-12-15')
            app.update()
            app.controls()
            self.assertIn('10:00',app.note.get())
            self.assertTrue(app.editor.instate(['!disabled']))
            app.enable(True)
            self.assertTrue(app.editor.instate(['disabled']))
            app.enable(False)
            self.assertTrue(app.editor.instate(['!disabled']))
            from types import SimpleNamespace
            from day_delete import identity
            video = Path(__file__).resolve()
            app.days['2026-12-15'] = [(datetime(2026,12,15),video,0,60)]
            app.records[video] = identity(video,app.source)
            with patch('timeline.Timeline.load'):
                editor = app.open_timeline()
                self.assertTrue(editor.daily)
                import threading
                editor.stream=threading.Event()
                ack=threading.Event()
                editor.results.put(('video',editor.stream,(1000,b'P6\n512 288\n255\n'+bytes(512*288*3),ack)))
                editor.after_cancel(editor.timer)
                editor.poll()
                self.assertTrue(ack.is_set())
                self.assertEqual(editor.photo.width(),512)
                editor.pause()
                editor.press(SimpleNamespace(x=256))
                editor.release(SimpleNamespace(x=256))
                self.assertEqual(editor.ms,30000)
                self.assertEqual(editor.times,[0,60000])
                editor.press(SimpleNamespace(x=16))
                editor.move(SimpleNamespace(x=136))
                editor.release(SimpleNamespace(x=136))
                editor.press(SimpleNamespace(x=496))
                editor.release(SimpleNamespace(x=376))
                self.assertFalse(editor.listing.curselection())
                with patch.object(editor,'stream_video') as stream, patch('timeline.threading.Thread') as thread:
                    editor.range_button.invoke()
                    selection,speed,stop=thread.call_args.kwargs['args']
                    self.assertEqual((selection.start,selection.end,speed),(15000,45000,1))
                    self.assertEqual(editor.ms,15000)
                    self.assertEqual(app.segments,[])
                    editor.cursor(23000)
                    editor.range_button.invoke()
                    self.assertTrue(stop.is_set())
                    editor.range_button.invoke()
                    resumed,_,_=thread.call_args.kwargs['args']
                    self.assertEqual((resumed.start,resumed.end),(23000,45000))
                    editor.pause()
                editor.add()
                self.assertEqual(len(app.segments),1)
                self.assertEqual((app.segments[0].start,app.segments[0].end),(15000,45000))
                editor.close()
                editor = app.open_timeline()
                self.assertEqual(editor.listing.size(),1)
                editor.files.current(1)
                editor.select()
                self.assertFalse(editor.daily)
                editor.listing.selection_set(0)
                editor.remove()
                self.assertEqual(app.segments,[])
                editor.close()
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
