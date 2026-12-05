"""Revisión local sin conexiones salientes ni procesos secundarios.

Ejecutar con python -I -S iniciar_local.py para omitir módulos de inicio externos.
"""
import sys


def local_review_policy(event, args):
    if event in ('socket.connect', 'socket.connect_ex', 'subprocess.Popen', 'os.system', 'os.posix_spawn'):
        raise PermissionError('La revisión local bloquea conexiones salientes y procesos secundarios.')
    if event == 'socket.bind':
        address = args[1]
        if isinstance(address, tuple) and address[0] not in ('127.0.0.1', '::1'):
            raise PermissionError('La revisión local solo escucha en loopback.')


sys.addaudithook(local_review_policy)

import os
from pathlib import Path
import runpy

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root))
os.environ['SAGUAPAC_HOST'] = '127.0.0.1'
os.environ['SAGUAPAC_PORT'] = '8506'
os.environ['HF_HUB_OFFLINE'] = '1'
os.environ['HF_HUB_DISABLE_TELEMETRY'] = '1'
os.environ['DO_NOT_TRACK'] = '1'
runpy.run_path(str(root / 'app.py'), run_name='__main__')
