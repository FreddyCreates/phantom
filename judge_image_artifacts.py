"""Bounded session-scoped image artifacts. No provider calls, filesystem path or model input."""
import hashlib,io,re,secrets,threading,time,warnings
from urllib.parse import unquote
from PIL import Image, ImageOps, UnidentifiedImageError
from judge_threads import require_thread

MAX_BYTES=5*1024*1024
MAX_PER_SESSION=3
MAX_GLOBAL_BYTES=64*1024*1024
MAX_GLOBAL_COUNT=64
DECODE_SLOT=threading.BoundedSemaphore(1)
class ImageRefused(ValueError):
    def __init__(self,message,status=400):super().__init__(message);self.status=status

def install(d):
    d.execute("""CREATE TABLE IF NOT EXISTS judge_image_artifacts(
      session TEXT NOT NULL, id TEXT NOT NULL, thread_id TEXT NOT NULL, name TEXT NOT NULL,
      mime TEXT NOT NULL, width INTEGER NOT NULL, height INTEGER NOT NULL, sha256 TEXT NOT NULL,
      size INTEGER NOT NULL, data BLOB, created INTEGER NOT NULL, removed INTEGER,
      PRIMARY KEY(session,id), FOREIGN KEY(session) REFERENCES sessions(id))""")

def safe_name(value,mime):
    if not isinstance(value,str) or len(value)>512:raise ImageRefused("Invalid image name.")
    name=unquote(value,errors='strict')
    name=re.sub(r'[^A-Za-z0-9 _.-]','_',name).strip(' .')[:64]
    stem=name.rsplit('.',1)[0].strip(' .') if '.' in name else name
    return (stem or 'image')+('.png' if mime=='image/png' else '.jpg')

def normalize(raw,mime):
    if mime not in ('image/png','image/jpeg') or not 24<=len(raw)<=MAX_BYTES:raise ImageRefused("Choose a PNG or JPEG up to 5 MB.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error',Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(raw),formats=['PNG','JPEG']) as im:
                if im.format!=('PNG' if mime=='image/png' else 'JPEG') or getattr(im,'n_frames',1)!=1:raise ImageRefused("Choose a single PNG or JPEG image.")
                w,h=im.size
                if not 1<=w<=4096 or not 1<=h<=4096 or w*h>8_000_000:raise ImageRefused("Image dimensions exceed the limit.")
                im.verify()
            with Image.open(io.BytesIO(raw),formats=['PNG','JPEG']) as im:
                im.load()
                oriented=ImageOps.exif_transpose(im)
                converted=oriented.convert('RGBA' if mime=='image/png' else 'RGB')
                # Fresh pixels with no source metadata, EXIF, profiles or appended data.
                clean=Image.new(converted.mode,converted.size);clean.paste(converted)
                out=io.BytesIO();clean.save(out,format='PNG' if mime=='image/png' else 'JPEG',**({} if mime=='image/png' else {'quality':90}))
                data=out.getvalue();w,h=clean.size
    except ImageRefused:raise
    except (OSError,ValueError,UnidentifiedImageError,Image.DecompressionBombWarning,Image.DecompressionBombError):raise ImageRefused("Image could not be safely decoded.") from None
    if len(data)>MAX_BYTES:raise ImageRefused("Normalized image exceeds 5 MB.")
    return data,w,h

def metadata(row):
    return {k:row[k] for k in ('id','thread_id','name','mime','width','height','sha256','size','created')}

def list_images(d,sid):
    return [metadata(r) for r in d.execute("SELECT id,thread_id,name,mime,width,height,sha256,size,created FROM judge_image_artifacts WHERE session=? AND removed IS NULL ORDER BY created,id",(sid,))]

def save_image(db,sid,thread_id,name,mime,data,w,h):
    digest=hashlib.sha256(data).hexdigest()
    with db() as d:
        d.execute("BEGIN IMMEDIATE");require_thread(d,sid,thread_id)
        old=d.execute("SELECT * FROM judge_image_artifacts WHERE session=? AND thread_id=? AND sha256=? AND removed IS NULL",(sid,thread_id,digest)).fetchone()
        if old:return metadata(old)
        own=d.execute("SELECT count(*) FROM judge_image_artifacts WHERE session=?",(sid,)).fetchone()[0]
        count,total=d.execute("SELECT count(*),coalesce(sum(size),0) FROM judge_image_artifacts").fetchone()
        if own>=MAX_PER_SESSION or count>=MAX_GLOBAL_COUNT or total+len(data)>MAX_GLOBAL_BYTES:raise ImageRefused("Workspace image allowance used.",429)
        ident=secrets.token_hex(16)
        d.execute("INSERT INTO judge_image_artifacts VALUES(?,?,?,?,?,?,?,?,?,?,?,NULL)",(sid,ident,thread_id,name,mime,w,h,digest,len(data),data,int(time.time())))
        return metadata(d.execute("SELECT * FROM judge_image_artifacts WHERE session=? AND id=?",(sid,ident)).fetchone())

def read_image(db,sid,ident):
    with db() as d:r=d.execute("SELECT * FROM judge_image_artifacts WHERE session=? AND id=? AND removed IS NULL",(sid,ident)).fetchone()
    if not r:raise ImageRefused("Image unavailable.",404)
    data=r['data']
    if not isinstance(data,bytes) or len(data)!=r['size'] or hashlib.sha256(data).hexdigest()!=r['sha256']:raise ImageRefused("Saved image integrity mismatch.",409)
    return metadata(r),data

def remove_image(db,sid,ident):
    with db() as d:
        d.execute("BEGIN IMMEDIATE")
        r=d.execute("SELECT removed FROM judge_image_artifacts WHERE session=? AND id=?",(sid,ident)).fetchone()
        if not r:raise ImageRefused("Image unavailable.",404)
        if r['removed'] is None:d.execute("UPDATE judge_image_artifacts SET removed=?,data=NULL WHERE session=? AND id=?",(int(time.time()),sid,ident))
        return {"ok":True,"id":ident}
