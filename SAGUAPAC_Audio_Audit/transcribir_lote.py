"""Reanuda solo transcripciones pendientes y evita dos lotes concurrentes."""
import msvcrt
import os
from pathlib import Path
import subprocess
import sys


def main():
    root = Path(__file__).resolve().parent
    launcher = root / 'Continuar_Transcripciones.py'
    if not launcher.is_file():
        print('No se encuentra Continuar_Transcripciones.py.', flush=True)
        return 1
    source = Path(os.environ.get('SAGUAPAC_AUDIO_DIR', str(Path.home() / 'Documents' / 'grabaciones' / 'grabaciones Saguapac')))
    output = Path(os.environ.get('SAGUAPAC_TRANSCRIPTION_OUTPUT_DIR', str(Path.home() / 'Documents' / 'grabaciones' / 'Transcripcion saguapac' / f'C_Users_{Path.home().name}_Documents_grabaciones_grabaciones Saguapac')))
    if not source.is_dir():
        print('No se encuentra la carpeta de audios: ' + str(source), flush=True)
        return 1
    if not output.is_dir():
        print('No se encuentra la carpeta de salida TXT: ' + str(output), flush=True)
        return 1
    # The OS releases this byte lock when the process exits, including after failure.
    with (root / 'transcripcion_lote.lock').open('a+b') as guard:
        guard.seek(0, 2)
        if guard.tell() == 0:
            guard.write(b'0')
            guard.flush()
        guard.seek(0)
        try:
            msvcrt.locking(guard.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            print('Ya hay un lote activo iniciado desde este lanzador. Usa una sola ventana.', flush=True)
            return 2
        try:
            print('Motor: habilidad transcribir-audios (whisper.cpp local).', flush=True)
            print('Entrada: ' + str(source), flush=True)
            print('Salida: ' + str(output), flush=True)
            print('Los TXT existentes y vigentes se omiten; solo se procesa lo pendiente.', flush=True)
            result = subprocess.call([sys.executable, '-u', str(launcher), '--entrada', str(source), '--salida', str(output)])
            print('Lote terminado correctamente.' if result == 0 else f'Lote con errores. Codigo: {result}', flush=True)
            return result
        except KeyboardInterrupt:
            print('Lote interrumpido. Revisa los resultados existentes antes de continuar.', flush=True)
            return 130
        finally:
            guard.seek(0)
            msvcrt.locking(guard.fileno(), msvcrt.LK_UNLCK, 1)


if __name__ == '__main__':
    sys.exit(main())
