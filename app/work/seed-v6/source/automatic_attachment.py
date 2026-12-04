"""Independent main-menu watcher for the seed recorded by Apply."""
import hashlib
import json
import logging
import msvcrt
import os
import subprocess
import sys
import time
from pathlib import Path

from install_state import read, save

STEAM_GAME_URL = 'steam://rungameid/650510'

PROBE = r"""
$ErrorActionPreference='Stop'
Add-Type @'
using System;
using System.Runtime.InteropServices;
public static class AdaMenuProbe {
 [DllImport("kernel32.dll")] public static extern IntPtr OpenProcess(uint access,bool inherit,int pid);
 [DllImport("kernel32.dll")] public static extern bool ReadProcessMemory(IntPtr h,IntPtr address,byte[] buffer,UIntPtr size,out UIntPtr read);
 [DllImport("kernel32.dll")] public static extern bool CloseHandle(IntPtr h);
}
'@
$games=@(Get-Process Zoe2Mars -ErrorAction SilentlyContinue)
if($games.Count -ne 1){exit 0}
$g=$games[0]
$expected='b96c63f680712651d92933d896ec65aeb95788c19857dd7114526cf7ccdc3b92'
if((Get-FileHash -LiteralPath $g.Path -Algorithm SHA256).Hash.ToLowerInvariant() -ne $expected){exit 0}
$h=[AdaMenuProbe]::OpenProcess(0x410,$false,$g.Id)
if($h -eq [IntPtr]::Zero){exit 0}
try {
 $b=New-Object byte[] 7
 $n=[UIntPtr]::Zero
 $address=[IntPtr]($g.MainModule.BaseAddress.ToInt64()+0x1535830)
 if(-not [AdaMenuProbe]::ReadProcessMemory($h,$address,$b,[UIntPtr]::new([uint32]7),[ref]$n)){exit 0}
 if($n.ToUInt64() -ne 7 -or [Text.Encoding]::ASCII.GetString($b) -ne "ntitle`0"){exit 0}
 @{pid=$g.Id;started=$g.StartTime.ToUniversalTime().Ticks.ToString();path=$g.Path}|ConvertTo-Json -Compress
} finally {[void][AdaMenuProbe]::CloseHandle($h)}
"""

def probe_menu():
    result = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', PROBE], capture_output=True, text=True, timeout=15, creationflags=0x08000000)
    if result.returncode or not result.stdout.strip():
        return None
    return json.loads(result.stdout)

def session_key(probe, game_root):
    if not probe or Path(probe['path']).resolve() != (Path(game_root)/'Zoe2Mars.exe').resolve():
        return None
    return [probe['pid'], probe['started']]


def start():
    import portable_paths
    subprocess.Popen([sys.executable, str(portable_paths.APP/'main.py'), '--watch-attachment'],
                     creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def launch_applied_game(state, package, seed):
    package = Path(package).resolve()
    if Path(read(state/'last-applied.json')['package']).resolve() != package:
        raise ValueError('The verified Apply record points to another build')
    receipt = read(package/'installation-journal.json')
    if receipt['status'] != 'installed' or receipt['seed'] != seed:
        raise ValueError('The Apply receipt does not confirm this seed')
    start()
    os.startfile(STEAM_GAME_URL)


def attach_once(state, probe):
    if not probe or not (state/'last-applied.json').is_file():
        return
    package = Path(read(state/'last-applied.json')['package']).resolve()
    receipt = read(package/'installation-journal.json')
    identity = session_key(probe, receipt['game_root'])
    if not identity or receipt['status'] != 'installed':
        return
    marker = state/'automatic-attachment-attempt.json'
    if marker.is_file() and read(marker)['session'] == identity:
        return
    script = package/'runtime/Attach-Full-Preview.ps1'
    body = script.read_bytes()
    if b'$RequireTitle' not in body:
        save(marker, dict(session=identity))
        logging.info('This seed predates automatic attachment. Use its manual attachment command.')
        return
    expected = read(package/'build-provenance.json')['package_hashes']['runtime/Attach-Full-Preview.ps1']
    if hashlib.sha256(body).hexdigest() != expected:
        raise ValueError('Attachment script differs from the sealed seed')
    if Path(read(state/'last-applied.json')['package']).resolve() != package:
        return
    # Persist before launching so restarting the watcher cannot repeat a partial attach.
    save(marker, dict(session=identity))
    result = subprocess.run([
        'powershell.exe', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
        '-File', str(script), '-AtMainMenu', '-RequireTitle', '-GameProcessId', str(identity[0]),
        '-ExpectedStartTicks', identity[1], '-GamePath', receipt['game_root'],
    ], capture_output=True, text=True, creationflags=0x08000000)
    logging.info('Attachment for %s exited %s\n%s\n%s', receipt['seed'], result.returncode,
                 result.stdout.strip(), result.stderr.strip())
    if result.returncode == 3:
        # The script exited before running any helper because the menu was left.
        save(marker, dict(session=None))


def watch(state):
    with (state/'automatic-attachment.lock').open('a+b') as lock:
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            return
        logging.basicConfig(filename=state/'automatic-attachment.log', level=logging.INFO,
                            format='%(asctime)s %(message)s', encoding='utf-8')
        logging.info('Background attachment watcher started')
        while True:
            try:
                if (state/'last-applied.json').is_file():
                    attach_once(state, probe_menu())
            except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
                logging.exception('Attachment check failed')
            time.sleep(3)
