"""Resume local transcription, locating existing TXT after source files were moved."""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess
from collections import defaultdict

SOURCE=Path(os.environ.get('SAGUAPAC_AUDIO_DIR', str(Path.home() / 'Documents' / 'grabaciones' / 'grabaciones Saguapac')))
OUTPUT=Path(os.environ.get('SAGUAPAC_TRANSCRIPTION_OUTPUT_DIR', str(Path.home() / 'Documents' / 'grabaciones' / 'Transcripcion saguapac' / f'C_Users_{Path.home().name}_Documents_grabaciones_grabaciones Saguapac')))
PROJECT=Path(os.environ.get('SAGUAPAC_TRANSCRIBER_PROJECT', str(Path.home() / 'Documents' / 'ChatGPT' / 'transcripcion')))
EXTENSIONS={'.aac','.aif','.aiff','.amr','.flac','.m4a','.m4b','.mp3','.mp4','.oga','.ogg','.opus','.wav','.webm','.wma'}


def plan(source,output):
    index=defaultdict(list)
    for txt in output.rglob('*.txt'):
        if txt.is_file():index[txt.name.casefold()].append(txt)
    audios=[p for p in source.rglob('*') if p.is_file() and p.suffix.lower() in EXTENSIONS]
    by_name=defaultdict(list)
    for audio in audios:by_name[audio.name.casefold()].append(audio)
    ready=[];moved=[];pending=[];conflicts=[]
    for audio in audios:
        stat=audio.stat()
        expected=output/audio.relative_to(source)
        expected=expected.with_name(expected.name+'.txt')
        matches=[p for p in index[audio.name.casefold()+'.txt'] if p.stat().st_size>0 and p.stat().st_mtime_ns>=stat.st_mtime_ns]
        if not matches:pending.append(audio);continue
        # Do not reuse conflicting TXT or different audio contents sharing a name.
        if len({p.read_bytes() for p in matches})>1 or (len(by_name[audio.name.casefold()])>1 and len({hashlib.sha256(p.read_bytes()).digest() for p in by_name[audio.name.casefold()]})>1):
            conflicts.append(audio);continue
        if expected in matches:ready.append(audio)
        else:moved.append(audio)
    return dict(ready=ready,moved=moved,pending=pending,conflicts=conflicts)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--entrada',type=Path,default=SOURCE)
    parser.add_argument('--salida',type=Path,default=OUTPUT)
    parser.add_argument('--comprobar',action='store_true')
    args=parser.parse_args()
    if not args.entrada.is_dir() or not args.salida.is_dir():
        parser.error('No se encuentra la carpeta de entrada o de TXT existentes.')
    result=plan(args.entrada,args.salida)
    print(f"TXT en su ruta: {len(result['ready'])} | TXT localizados en subcarpetas: {len(result['moved'])} | Pendientes: {len(result['pending'])} | Conflictos: {len(result['conflicts'])}",flush=True)
    print('Salida de nuevos TXT: '+str(args.salida),flush=True)
    if result['conflicts']:
        print('Hay resultados incompatibles. No se inicia Whisper; revisa estos archivos:')
        for audio in result['conflicts']:print(str(audio))
        return 2
    if args.comprobar or not result['pending']:return 0
    uv=PROJECT/'.bootstrap'/'bin'/'uv.exe'
    if not uv.is_file():parser.error('No se encuentra el uv del transcriptor instalado.')
    # Existing expected TXT are skipped by the producer; moved outputs are explicit skips.
    base=[str(uv),'run','--offline','--locked','--project',str(PROJECT),'python','-u',str(PROJECT/'transcribir.py'),str(args.entrada),'--salida',str(args.salida)]
    omitted=[]
    for audio in result['moved']:omitted.extend(['--omitir',str(audio)])
    if len(subprocess.list2cmdline(base+omitted))>30000:
        print('Demasiados archivos movidos para una llamada segura. No se inicia Whisper.')
        return 2
    environment=os.environ.copy()
    environment.setdefault('UV_CACHE_DIR',str(PROJECT/'.bootstrap'/'cache'))
    return subprocess.call(base+omitted,env=environment)


if __name__=='__main__':raise SystemExit(main())
