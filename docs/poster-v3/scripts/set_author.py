"""python3 -I set_author.py <pdf> <author>

Chrome does not copy <meta name="author"> into the PDF. This appends a standard incremental
update that re-writes the document information dictionary with /Author added."""
import re
import sys
from pathlib import Path

path, author = Path(sys.argv[1]), sys.argv[2]
pdf = path.read_bytes()
tail = pdf[pdf.rindex(b"trailer"):]
info = int(re.search(rb"/Info (\d+) 0 R", tail).group(1))
size = int(re.search(rb"/Size (\d+)", tail).group(1))
root = re.search(rb"/Root (\d+ 0 R)", tail).group(1)
prev = int(re.search(rb"startxref\s+(\d+)", tail).group(1))
body = re.search(rb"(?:^|\n)%d 0 obj\s*<<(.*?)>>\s*endobj" % info, pdf, re.S).group(1)
assert b"/Author" not in body
body += b"\n/Author (" + author.encode("ascii").replace(b"(", b"\\(").replace(b")", b"\\)") + b")"
out = pdf if pdf.endswith(b"\n") else pdf + b"\n"
offset = len(out)
out += b"%d 0 obj\n<<%s>>\nendobj\n" % (info, body)
xref = len(out)
out += b"xref\n%d 1\n%010d 00000 n \n" % (info, offset)
out += b"trailer\n<</Size %d\n/Root %s\n/Info %d 0 R\n/Prev %d>>\nstartxref\n%d\n%%%%EOF\n" % (size, root, info, prev, xref)
path.write_bytes(out)
