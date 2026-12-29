#!/usr/bin/env python3
"""Download the dataset ZIP from Google Drive, check it and unpack it into data/.

Needs Python 3.10 and nothing but the standard library. Works on Linux, macOS and Windows.

    python download_data.py                  download, check, unpack, delete the ZIP
    python download_data.py --zip PATH       use a ZIP you already downloaded
    python download_data.py --verify         check the unpacked files against data/SHA256SUMS.txt
"""
import argparse
import hashlib
import http.client
import http.cookiejar
import os
import shutil
import stat
import sys
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from html.parser import HTMLParser
from pathlib import Path

# ----------------------------------------------------------------- the dataset file
FILE_ID = "1s4hbbZT5V7Su5gSs0iL2nH10tx2_NDbU"
SHARE_LINK = "https://drive.google.com/open?id=1s4hbbZT5V7Su5gSs0iL2nH10tx2_NDbU"
FILE_NAME = "sentinel2-seasonal-field-boundaries-dataset.zip"
SIZE_BYTES = 5244167029
SHA256 = "3c5e98107a432c3e59f1bebcbf6749ce979ddf08444f1c1e4d82e80d7cfb5f52"
UNPACKED_BYTES = 5431127119
DOWNLOAD_URL = "https://drive.usercontent.google.com/download?id={id}&export=download&confirm=t"
# -----------------------------------------------------------------

CHUNK = 1 << 20
ATTEMPTS = 5
SUMS = "data/SHA256SUMS.txt"


class Problem(Exception):
    """A failure that is reported to the user in one message."""


class FormReader(HTMLParser):
    """Reads the download form on the page Google shows instead of a large file."""

    def __init__(self):
        super().__init__()
        self.action = None
        self.fields = {}
        self._inside = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "form" and self.action is None:
            self.action = a.get("action")
            self._inside = True
        elif tag == "input" and self._inside and a.get("name"):
            self.fields[a["name"]] = a.get("value") or ""

    def handle_endtag(self, tag):
        if tag == "form":
            self._inside = False


def gb(n):
    return "%.2f GB" % (n / 1e9) if n >= 1e8 else "%.1f MB" % (n / 1e6)


def make_opener():
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))


def open_url(opener, url, start=0, end=None):
    """Open url, asking for the bytes from start. Follows the Google confirmation page once."""
    headers = {"User-Agent": "dataset-downloader"}
    if start or end is not None:
        headers["Range"] = "bytes=%d-%s" % (start, "" if end is None else end)
    response = opener.open(urllib.request.Request(url, headers=headers), timeout=60)
    if "text/html" not in response.headers.get("Content-Type", ""):
        return response
    page = response.read(2_000_000).decode("utf-8", "replace")
    response.close()
    form = FormReader()
    form.feed(page)
    if not form.action or not form.fields:
        raise Problem("Google returned a web page instead of the file (no download form on it).")
    action = urllib.parse.urljoin(url, form.action)
    joiner = "&" if "?" in action else "?"
    retry = action + joiner + urllib.parse.urlencode(form.fields)
    response = opener.open(urllib.request.Request(retry, headers=headers), timeout=60)
    if "text/html" in response.headers.get("Content-Type", ""):
        response.close()
        raise Problem("Google returned a web page instead of the file, even after confirming.")
    return response


def progress(done, total):
    pct = 100.0 * done / total if total else 0.0
    sys.stdout.write("\r  %5.1f%%  %s of %s   " % (pct, gb(done), gb(total)))
    sys.stdout.flush()


def download(url, part):
    """Fill `part` up to SIZE_BYTES, resuming what is already there."""
    opener = make_opener()
    failures = 0
    while True:
        have = part.stat().st_size if part.exists() else 0
        if have > SIZE_BYTES:
            part.unlink()
            have = 0
        if have == SIZE_BYTES:
            return
        before = have
        try:
            with open_url(opener, url, start=have) as response:
                if have and response.status == 206:
                    got = response.headers.get("Content-Range", "")
                    if not got.startswith("bytes %d-" % have):
                        raise Problem("The server answered a different byte range: %r" % got)
                    mode = "ab"
                    print("Resuming at %s." % gb(have))
                else:
                    if have:
                        print("The server does not resume. Starting again from the beginning.")
                    mode, have, before = "wb", 0, 0
                with open(part, mode) as out:
                    while True:
                        block = response.read(CHUNK)
                        if not block:
                            break
                        out.write(block)
                        have += len(block)
                        progress(have, SIZE_BYTES)
                        if have > SIZE_BYTES:
                            raise Problem("The server sent more data than the dataset file holds.")
            print()
        except (urllib.error.URLError, http.client.HTTPException, TimeoutError, ConnectionError) as err:
            print("\nThe download was interrupted: %s" % err)
        now = part.stat().st_size if part.exists() else 0
        if now == SIZE_BYTES:
            return
        failures = 0 if now > before else failures + 1
        if failures >= ATTEMPTS:
            raise Problem("The download did not finish (%s of %s). Run the command again to resume."
                          % (gb(now), gb(SIZE_BYTES)))
        print("Trying again.")


def sha256_of(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while True:
            block = handle.read(CHUNK)
            if not block:
                return digest.hexdigest()
            digest.update(block)


def check_zip_file(path):
    print("Checking size and sha256 of %s ..." % path.name)
    size = path.stat().st_size
    if size != SIZE_BYTES:
        raise Problem("Wrong size: %d bytes, expected %d." % (size, SIZE_BYTES))
    if sha256_of(path) != SHA256:
        raise Problem("Wrong sha256: the file is damaged or is not the dataset.")
    print("  size and sha256 are correct.")


def safe_members(archive, dest):
    """Every member, checked before anything is written. Only files under data/ are accepted."""
    data_root = os.path.realpath(dest / "data")
    members = []
    for info in archive.infolist():
        name = info.filename
        parts = name.rstrip("/").split("/")
        bad = (name.startswith("/") or "\\" in name or ":" in name or parts[0] != "data"
               or any(p in ("", ".", "..") for p in parts)
               or stat.S_ISLNK(info.external_attr >> 16))
        if not bad:
            real = os.path.realpath(dest.joinpath(*parts))
            bad = real != data_root and not real.startswith(data_root + os.sep)
        if bad:
            raise Problem("Refused: the ZIP holds a member that must not be unpacked: %r. Nothing was unpacked." % name)
        members.append((info, parts))
    return members


def unpack(path, dest):
    try:
        with zipfile.ZipFile(path) as archive:
            members = safe_members(archive, dest)
            need = sum(info.file_size for info, _ in members)
            check_space(dest, need, "to unpack")
            total = len(members)
            for n, (info, parts) in enumerate(members, 1):
                target = dest.joinpath(*parts)
                if info.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(info) as source, open(target, "wb") as out:
                    shutil.copyfileobj(source, out, CHUNK)
                if n % 50 == 0 or n == total:
                    sys.stdout.write("\r  unpacked %d of %d" % (n, total))
                    sys.stdout.flush()
            print()
    except zipfile.BadZipFile as err:
        raise Problem("The ZIP is damaged: %s" % err)


def verify(dest):
    sums = dest / SUMS
    if not sums.is_file():
        raise Problem("%s is missing: the dataset is not unpacked here." % SUMS)
    print("Checking every unpacked file against %s ..." % SUMS)
    checked, bad = 0, []
    for line in sums.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        expected, name = line.split(None, 1)
        name = name.lstrip("*").strip()
        target = dest / name
        if not name.startswith("data/"):
            target = dest / "data" / name
        if not target.is_file():
            bad.append("missing: " + name)
        elif sha256_of(target) != expected.lower():
            bad.append("changed: " + name)
        checked += 1
    if bad or not checked:
        for entry in bad[:20]:
            print("  " + entry)
        raise Problem("Verification failed: %d of %d files are wrong." % (len(bad), checked))
    print("  all %d files are correct." % checked)


def check_space(dest, need, why):
    free = shutil.disk_usage(dest).free
    print("Free disk space: %s. Needed %s: %s." % (gb(free), why, gb(need)))
    if free < need:
        raise Problem("Not enough free disk space in %s." % dest)


def next_steps():
    py = r".venv\Scripts\python" if os.name == "nt" else ".venv/bin/python"
    print("\nDone. Next, run the web app (see README.md):")
    print("  %s -I -B webapp/manage.py migrate" % py)
    for run in ("val", "pk", "mosaic-pk", "mosaic-fr", "mosaic-at"):
        print("  %s -I -B webapp/manage.py load_demo data/processed/demo/%s/demo_manifest.json" % (py, run))
    print("  %s -I -B webapp/manage.py runserver 127.0.0.1:8000" % py)


def run(args):
    dest = Path(args.dest).resolve()
    dest.mkdir(parents=True, exist_ok=True)
    if args.verify and not args.zip and (dest / SUMS).is_file():
        verify(dest)
        return

    downloaded = False
    if args.zip:
        path = Path(args.zip).resolve()
        if not path.is_file():
            raise Problem("No such file: %s" % path)
        check_zip_file(path)
    elif (dest / FILE_NAME).is_file():
        path = dest / FILE_NAME
        print("Found %s, not downloading again." % FILE_NAME)
        check_zip_file(path)
    else:
        path = dest / FILE_NAME
        part = dest / (FILE_NAME + ".part")
        have = part.stat().st_size if part.exists() else 0
        check_space(dest, max(SIZE_BYTES - have, 0) + UNPACKED_BYTES,
                    "(ZIP %s plus unpacked files %s)" % (gb(SIZE_BYTES), gb(UNPACKED_BYTES)))
        url = args.url or DOWNLOAD_URL.format(id=FILE_ID)
        try:
            download(url, part)
        except Problem as err:
            raise Problem("%s\n\nYou can download the file in a web browser instead:\n  %s\n"
                          "and then run:  download_data.py --zip <path to the downloaded file>" % (err, SHARE_LINK))
        try:
            check_zip_file(part)
        except Problem:
            part.unlink()  # a bad file must not be resumed
            raise
        os.replace(part, path)
        downloaded = True

    unpack(path, dest)
    if args.verify:
        verify(dest)
    # only a ZIP that this run downloaded is deleted
    if downloaded and not args.keep_zip:
        path.unlink()
        print("Deleted the downloaded ZIP (use --keep-zip to keep it).")
    next_steps()


def main(argv=None):
    parser = argparse.ArgumentParser(description="Download, check and unpack the dataset.")
    parser.add_argument("--zip", metavar="PATH", help="use an already downloaded ZIP (it is never deleted)")
    parser.add_argument("--keep-zip", action="store_true",
                        help="keep the downloaded ZIP (default: delete it after a verified unpack)")
    parser.add_argument("--verify", action="store_true",
                        help="check every unpacked file against data/SHA256SUMS.txt")
    parser.add_argument("--dest", metavar="DIR", default=str(Path(__file__).resolve().parent),
                        help="project folder to unpack into (default: the folder of this script)")
    parser.add_argument("--url", metavar="URL",
                        help="alternative download address (the file must still have the same size and sha256)")
    args = parser.parse_args(argv)
    try:
        run(args)
    except Problem as err:
        print("\nERROR: %s" % err)
        return 1
    except OSError as err:
        print("\nERROR: %s" % err)
        return 1
    except KeyboardInterrupt:
        print("\nStopped. Run the command again to resume.")
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
