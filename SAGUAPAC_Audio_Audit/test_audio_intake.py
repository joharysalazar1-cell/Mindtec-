import os
import shutil
import sqlite3
import tempfile
import time
import unittest
from unittest.mock import patch
import wave
from pathlib import Path
import app


class AudioIntakeTests(unittest.TestCase):
    def test_recursive_days_deduplication_and_copy_in_progress(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            original_db = app.DB
            app.DB = root / 'test.sqlite3'
            try:
                schema_db = app.db_connect()
                try:
                    with patch.object(app, 'db_connect', return_value=schema_db):
                        app.init_db()
                finally:
                    schema_db.close()
                for day, frames in [('2026-12-01', 100), ('2026-12-02', 200)]:
                    folder = root / day
                    folder.mkdir()
                    path = folder / ('out-+59160000001-31-' + day + '.wav')
                    with wave.open(str(path), 'wb') as wav:
                        wav.setnchannels(1)
                        wav.setsampwidth(2)
                        wav.setframerate(8000)
                        wav.writeframes(b'\x00\x00' * frames)
                    os.utime(path, (time.time()-60, time.time()-60))
                first = next((root / '2026-12-01').glob('*.wav'))
                shutil.copyfile(first, root / '2026-12-02' / 'duplicate.wav')
                os.utime(root / '2026-12-02' / 'duplicate.wav', (time.time()-60,time.time()-60))
                shutil.copyfile(first, root / 'copying.wav')
                cache = {}
                db = app.db_connect()
                try:
                    with db:
                        result = app.scan_audio_folder(db, root, stable_only=True, cache=cache)
                        self.assertEqual(len(result['imported']), 2)
                        self.assertEqual(len(result['already_registered']), 1)
                        self.assertEqual(len(result['incomplete']), 1)
                    with db:
                        repeat = app.scan_audio_folder(db, root, stable_only=True, cache=cache)
                        self.assertEqual(len(repeat['imported']), 0)
                        self.assertEqual(db.execute('SELECT COUNT(*) FROM audios').fetchone()[0], 2)
                    record=next(r for r in db.execute('SELECT * FROM audios') if '2026-12-02' in r['filename'])
                    original=Path(record['stored_path'])
                    destination=root/'moved'/original.name
                    destination.parent.mkdir()
                    original.rename(destination)
                    with db:
                        db.execute("UPDATE audios SET transcript='original text',transcript_state='completada',review_state='Validado' WHERE id=?",(record['id'],))
                        relocated=app.scan_audio_folder(db,root,stable_only=True,cache=cache)
                        self.assertEqual(len(relocated['relocated']),1)
                        current=db.execute('SELECT * FROM audios WHERE id=?',(record['id'],)).fetchone()
                        self.assertEqual(current['stored_path'],str(destination))
                        self.assertEqual(current['transcript'],'original text')
                        self.assertEqual(current['review_state'],'Validado')
                        self.assertEqual(db.execute('SELECT COUNT(*) FROM audios').fetchone()[0],2)
                finally:
                    db.close()
            finally:
                app.DB = original_db


if __name__ == '__main__':
    unittest.main()
