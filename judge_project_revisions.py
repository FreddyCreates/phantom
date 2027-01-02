"""Versioned, session/thread-scoped static project revisions.
No code execution, provider calls, target selection, credential or deployment authority.
The original model build/receipt is immutable; later changes are user edits.
"""
import copy,hashlib,io,json,re,time,zipfile
from project_artifact import canonical,manifest,archive,make_preview,InvalidProject
from judge_design_ast import compile_design,clean
from judge_site_ast import compile_site,site_manifest,site_previews,site_archive
from judge_threads import require_thread,work_thread

MAX_REVISIONS=8
class RevisionRejected(ValueError):
    def __init__(self,message,status=400):super().__init__(message);self.status=status

def install(d):
    d.executescript("""CREATE TABLE IF NOT EXISTS judge_project_revisions(
      session TEXT NOT NULL,version INTEGER NOT NULL CHECK(version BETWEEN 1 AND 8),
      request_id TEXT NOT NULL,thread_id TEXT NOT NULL,base_sha256 TEXT NOT NULL,
      project_sha256 TEXT NOT NULL,design_json TEXT NOT NULL,note TEXT NOT NULL,
      created INTEGER NOT NULL,PRIMARY KEY(session,version),UNIQUE(session,request_id),
      FOREIGN KEY(session) REFERENCES sessions(id));""")
def sha(raw):return hashlib.sha256(raw).hexdigest()
def compile_for(kind,design):
    if kind=="single":
        p,g=compile_design(canonical(design));m=manifest(p);m["generation"]=g
        return {"project":p,"manifest":m,"preview":make_preview(p)}
    if kind=="multipage":
        p,g=compile_site(canonical(design));m=site_manifest(p,g);previews=site_previews(p,g)
        return {"project":p,"manifest":m,"preview":previews["index.html"],"preview_pages":previews}
    raise InvalidProject("No editable compiler")
def original_kind(original):
    g=original.get("manifest",{}).get("generation",{})
    if not isinstance(g,dict):return None
    return {"phantom-design-v2":"single","phantom-site-v3":"multipage"}.get(g.get("compiler"))
def verified_original(original):
    kind=original_kind(original)
    if not kind:return None
    try:
        compiled=compile_for(kind,original["manifest"]["generation"]["design_spec"])
        if any(original.get(k)!=v for k,v in compiled.items()):raise InvalidProject("Original source mismatch")
    except (ValueError,TypeError,KeyError,RecursionError):raise RevisionRejected("Original project could not be verified.",409) from None
    return kind,compiled
def handoff(artifact,meta):
    return {"format":"phantom-static-deployment-handoff/v1","revision":meta["version"],"source_sha256":meta["source_sha256"],"parent_source_sha256":meta["parent_source_sha256"],"entry":"index.html","output_directory":".","publish_files":[x["name"] for x in artifact["manifest"]["files"]],"exclude_from_publication":["phantom-manifest.json","PHANTOM-REVISION.json","REVIEW.txt"],"build_command":None,"runtime":None,"status":"review_required","deployment":"not deployed","provider":"not selected","origin":meta["origin"],"note":meta["note"]}
def package(artifact,meta):
    p,m=artifact["project"],artifact["manifest"];g=m["generation"]
    raw=site_archive(p,g) if m["format"]=="phantom-multipage-static/v3" else archive(p,g)
    output=io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(raw)) as src, zipfile.ZipFile(output,"w",compression=zipfile.ZIP_DEFLATED) as z:
        for info in src.infolist():z.writestr(info,src.read(info.filename))
        info=zipfile.ZipInfo("PHANTOM-REVISION.json",date_time=(1980,1,1,0,0,0));info.external_attr=0o100644<<16;info.compress_type=zipfile.ZIP_DEFLATED
        z.writestr(info,canonical(handoff(artifact,meta)).encode())
    return output.getvalue()
def metadata(artifact,version,parent,note,created):
    out={"version":version,"source_sha256":artifact["manifest"]["project_sha256"],"parent_source_sha256":parent,"origin":"original model design" if version==0 else "user-reviewed design revision","note":note,"created":created}
    out["zip_sha256"]=sha(package(artifact,out));out["download"]="/api/build/revisions/"+str(version)+".zip"
    return out
def snapshots(d,sid,original):
    checked=verified_original(original)
    if not checked:return []
    kind,base=checked
    out=[(base,metadata(base,0,None,"Original build",None))]
    rows=d.execute("SELECT * FROM judge_project_revisions WHERE session=? ORDER BY version",(sid,)).fetchall()
    if len(rows)>MAX_REVISIONS:raise RevisionRejected("Project history unavailable.",409)
    for row in rows:
        prev=out[-1][1]
        try:
            if row["version"]!=prev["version"]+1 or row["base_sha256"]!=prev["source_sha256"] or row["thread_id"]!=work_thread(d,sid,"build"):raise InvalidProject("Revision chain mismatch")
            item=compile_for(kind,json.loads(row["design_json"]))
            if item["manifest"]["project_sha256"]!=row["project_sha256"]:raise InvalidProject("Revision source mismatch")
            out.append((item,metadata(item,row["version"],row["base_sha256"],row["note"],row["created"])))
        except (ValueError,TypeError,KeyError,RecursionError):raise RevisionRejected("Saved project revision integrity mismatch.",409) from None
    return out

def read_original(d,sid):
    row=d.execute("SELECT result FROM runs WHERE session=? AND kind='build' AND state='complete'",(sid,)).fetchone()
    if not row:raise RevisionRejected("Completed project unavailable.",404)
    return json.loads(row["result"])

def resume_checkpoint(artifact,meta,thread):
    # Structured recovery information is derived from retained source, not
    # reconstructed from the user's brief or a model's claimed actions.
    m=artifact["manifest"];design=m["generation"]["design_spec"]
    if "pages" in design:
        page_facts=[{"path":"index.html" if x["slug"]=="home" else x["slug"]+".html","heading":x["heading"]} for x in design["pages"]]
    else:page_facts=[{"path":"index.html","heading":design["hero_heading"]}]
    file_by_name={x["name"]:x["sha256"] for x in m["files"]}
    for fact in page_facts:fact["sha256"]=file_by_name[fact["path"]]
    out={"format":"phantom-project-resume/v1","thread_id":thread,"version":meta["version"],
         "source_sha256":meta["source_sha256"],"parent_source_sha256":meta["parent_source_sha256"],"package_sha256":meta["zip_sha256"],
         "decision":meta["note"],"page_facts":page_facts,"source_files":m["files"],
         "validation_receipt":{"compiler":m["generation"]["compiler"],"design_sha256":m["generation"]["design_sha256"],"result":"retained design recompiled and exact source verified","code_execution":"none"},
         "next_action":"Review the exact source package and choose an authorized hosting target manually.",
         "deployment":"not deployed","external_action":"none"}
    out["sha256"]=sha(canonical(out).encode())
    return out

def current(d,sid,original):
    all_versions=snapshots(d,sid,original)
    if not all_versions:return original
    artifact,meta=all_versions[-1]
    result={**original,**artifact} if meta["version"]==0 else {**artifact,"original_model_receipt":original.get("receipt")}
    result["project_revision"]=meta
    result["revision_history"]=[v for _,v in all_versions]
    result["deployment_handoff"]=handoff(artifact,meta)
    result["project_resume"]=resume_checkpoint(artifact,meta,work_thread(d,sid,"build"))
    return result

def revise(db,sid,body):
    if not isinstance(body,dict) or set(body)!={"request_id","thread_id","base_version","base_sha256","design","note","consent"} or body["consent"] is not True or not isinstance(body["request_id"],str) or not re.fullmatch("[a-f0-9]{32}",body["request_id"]) or type(body["base_version"]) is not int or not 0<=body["base_version"]<=MAX_REVISIONS or not isinstance(body["base_sha256"],str) or not re.fullmatch("[a-f0-9]{64}",body["base_sha256"]):
        raise RevisionRejected("Review an exact project revision first.")
    if not isinstance(body["design"],dict) or len(canonical(body["design"]).encode())>18000:raise RevisionRejected("Invalid design revision.")
    try:note=clean(body["note"],200)
    except InvalidProject:raise RevisionRejected("Write a short public revision description.") from None
    with db() as d:
        d.execute("BEGIN IMMEDIATE")
        thread=require_thread(d,sid,body["thread_id"])
        if work_thread(d,sid,"build")!=thread:raise RevisionRejected("Open the project's original conversation.",409)
        original=read_original(d,sid);versions=snapshots(d,sid,original)
        if not versions:raise RevisionRejected("This original project has no retained editable design.",409)
        kind=original_kind(original)
        try:changed=compile_for(kind,body["design"])
        except (ValueError,TypeError,KeyError,RecursionError):raise RevisionRejected("Revision does not match the static design contract.") from None
        design_json=canonical(changed["manifest"]["generation"]["design_spec"])
        prior=d.execute("SELECT * FROM judge_project_revisions WHERE session=? AND request_id=?",(sid,body["request_id"])).fetchone()
        if prior:
            if prior["thread_id"]!=thread or prior["base_sha256"]!=body["base_sha256"] or prior["version"]!=body["base_version"]+1 or prior["design_json"]!=design_json or prior["note"]!=note:raise RevisionRejected("Revision request differs from its saved result.",409)
            return {"revision":versions[prior["version"]][1],"replayed":True}
        head=versions[-1][1]
        if head["version"]!=body["base_version"] or head["source_sha256"]!=body["base_sha256"]:raise RevisionRejected("Project changed. Reopen the current version before editing.",409)
        if head["version"]>=MAX_REVISIONS:raise RevisionRejected("Revision limit reached. Download the saved source package.",429)
        digest=changed["manifest"]["project_sha256"]
        if digest==head["source_sha256"]:raise RevisionRejected("No source changes to save.",400)
        version=head["version"]+1;created=int(time.time())
        d.execute("INSERT INTO judge_project_revisions VALUES(?,?,?,?,?,?,?,?,?)",(sid,version,body["request_id"],thread,head["source_sha256"],digest,design_json,note,created))
        return {"revision":metadata(changed,version,head["source_sha256"],note,created),"replayed":False}
def revision_package(db,sid,version):
    with db() as d:
        d.execute("BEGIN")
        versions=snapshots(d,sid,read_original(d,sid))
        if type(version) is not int or not 0<=version<len(versions):raise RevisionRejected("Revision unavailable.",404)
        artifact,meta=versions[version]
        raw=package(artifact,meta)
        if sha(raw)!=meta["zip_sha256"]:raise RevisionRejected("Revision package integrity mismatch.",409)
        return raw,meta
