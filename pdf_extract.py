"""Bounded portable PDF page extraction, launched in a separate process."""
import sys,resource
from pypdf import PdfReader
resource.setrlimit(resource.RLIMIT_AS,(384*1024*1024,384*1024*1024))
resource.setrlimit(resource.RLIMIT_CPU,(8,9))
reader=PdfReader(sys.argv[1],strict=False)
if reader.is_encrypted:raise SystemExit("Encrypted document unsupported")
page=int(sys.argv[2]);assert 1<=page<=100 and page<=len(reader.pages)
print((reader.pages[page-1].extract_text() or "")[:14000])
