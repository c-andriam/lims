"""Report visible open descriptors without displaying arguments or releasing locks."""
import fcntl
import os
from pathlib import Path
import stat
import sys

lock = Path.home() / ".local/share/trimeta-lims/operations.lock"
try:
    fd = os.open(lock, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
except FileNotFoundError:
    print("Fichier de verrou absent. Relancer make.")
    sys.exit(0)
info = os.fstat(fd)
if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid():
    sys.exit("Fichier de verrou inattendu.")
try:
    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
except BlockingIOError:
    pass
else:
    print("Verrou libre. Relancer la commande.")
    sys.exit(0)
finally:
    os.close(fd)

print("Verrou occupé. Processus visibles ayant ouvert operations.lock :")
seen = False
for proc in Path("/proc").glob("[0-9]*"):
    try:
        if proc.stat().st_uid != os.getuid():
            continue
        for ref in (proc / "fd").iterdir():
            try:
                if not os.path.samestat(info, ref.stat()):
                    continue
            except OSError:
                continue
            name = (proc / "comm").read_bytes().strip().decode(errors="replace")
            print("PID %s  nom %r" % (proc.name, name))
            seen = True
            break
    except OSError:
        continue
if not seen:
    print("Aucun processus visible. Vérifier avec make lock-status.")
print("Ne pas supprimer le verrou. Attendre la fin de l’opération avant de relancer.")
sys.exit(75)
