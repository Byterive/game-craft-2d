"""Shared file writing for game-craft-2d scripts.

A write never replaces one of the run's input files, never writes through a
symbolic or hard link or through a linked folder that leads out of the folder
it runs in, and lands atomically: the text goes to a temporary
file in the same folder, is flushed to disk, then replaces the target.
"""
import os
import tempfile


class RefusedWrite(Exception):
    pass


def _same_file(a, b):
    try:
        return os.path.samefile(a, b)
    except OSError:
        return os.path.abspath(a) == os.path.abspath(b)


def _below(path, base):
    path, base = os.path.normcase(path), os.path.normcase(base)
    return path == base or path.startswith(base.rstrip(os.sep) + os.sep)


def check_folder(folder):
    """Raise RefusedWrite if folder looks like it is inside the folder this runs in, but a link leads out of it."""
    base = os.path.realpath(os.getcwd())
    folder = os.path.abspath(folder)
    if _below(os.path.realpath(folder), base):
        return
    here = folder
    while True:
        if _below(os.path.realpath(here), base):
            raise RefusedWrite("%s goes through a linked folder that leads out of %s" % (folder, base))
        parent = os.path.dirname(here)
        if parent == here:
            return
        here = parent


def check_target(path, inputs=(), replace_ok=False):
    """Raise RefusedWrite if writing to path is not safe."""
    path = os.path.normpath(path)
    if os.path.islink(path):
        raise RefusedWrite("%s is a link; write to a regular file instead" % path)
    for src in inputs:
        if os.path.exists(path) and os.path.exists(src) and _same_file(path, src):
            raise RefusedWrite("%s is one of this run's inputs; choose another output file" % path)
    if os.path.exists(path):
        if os.path.isdir(path):
            raise RefusedWrite("%s is a folder" % path)
        if os.stat(path).st_nlink > 1:
            raise RefusedWrite("%s has other hard links; writing would change them too" % path)
        if not replace_ok:
            raise RefusedWrite("%s already exists; pass --replace to replace it" % path)
    parent = os.path.dirname(os.path.abspath(path))
    check_folder(parent)
    if not os.path.isdir(parent):
        raise RefusedWrite("folder %s does not exist" % parent)


def write_text(path, text, inputs=(), replace_ok=False):
    path = os.path.normpath(path)       # the path that is checked is the path that is written, also with ".." after a link
    check_target(path, inputs, replace_ok)
    parent = os.path.dirname(os.path.abspath(path))
    fd, tmp = tempfile.mkstemp(prefix=".tmp-", dir=parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise
