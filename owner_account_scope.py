"""Dormant private owner-account directory. NOT a public login or signup service.

The caller must inject an independently verified, trusted owner-identity adapter.
This module has no guest-cookie bridge, credentials, IdP client, HTTP route, or
authorization to activate an account. It only models scoped private records.
"""
from contextlib import contextmanager
from dataclasses import dataclass
import hashlib,hmac,json,os,re,secrets,sqlite3,time
from pathlib import Path

@dataclass(frozen=True)
class VerifiedOwnerSubject:
    issuer: str
    subject: str

class AccountScopeError(ValueError):pass

class OwnerAccountDirectory:
    def __init__(self,private_dir,identity_verifier,subject_hmac_key):
        # This is deliberately a separate private root from judge-demo.sqlite.
        if not callable(identity_verifier) or not isinstance(subject_hmac_key,bytes) or len(subject_hmac_key)<32:
            raise AccountScopeError("Trusted identity verifier and owner-held key required")
        root=Path(private_dir)
        root.mkdir(mode=0o700,parents=True,exist_ok=True)
        if root.is_symlink() or root.stat().st_mode&0o077 or (root/"judge-demo.sqlite").exists():
            raise AccountScopeError("Separate private owner-account directory required")
        p=root/"owner-accounts.sqlite"
        if p.is_symlink() or p.exists() and p.stat().st_mode&0o077:
            raise AccountScopeError("Private owner-account storage required")
        if not p.exists():
            fd=os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600);os.close(fd)
        self.path=p;self.verify=identity_verifier;self.key=subject_hmac_key
        with self.db() as d:
            d.executescript("""CREATE TABLE IF NOT EXISTS owner_accounts(
                account_id TEXT PRIMARY KEY, subject_digest TEXT NOT NULL UNIQUE,
                state TEXT NOT NULL CHECK(state IN ('active','revoked')), created INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS owner_workspaces(
                workspace_id TEXT PRIMARY KEY, account_id TEXT NOT NULL REFERENCES owner_accounts(account_id),
                created INTEGER NOT NULL, state TEXT NOT NULL CHECK(state IN ('active','revoked')));
            """)
    @contextmanager
    def db(self):
        d=sqlite3.connect(self.path,timeout=5);d.row_factory=sqlite3.Row
        try:
            d.execute("PRAGMA foreign_keys=ON");d.execute("PRAGMA synchronous=FULL")
            with d:yield d
        finally:d.close()
    def _subject(self,proof):
        # Never assume a claimed email/account ID/body subject is authentication.
        try:principal=self.verify(proof)
        except Exception:raise AccountScopeError("Verified owner authentication required") from None
        if not isinstance(principal,VerifiedOwnerSubject):
            raise AccountScopeError("Verified owner authentication required")
        for value in (principal.issuer,principal.subject):
            if not isinstance(value,str) or not value or len(value.encode("utf-8"))>256 or any(ord(c)<32 for c in value):
                raise AccountScopeError("Unverified owner identity shape")
        raw=json.dumps([principal.issuer,principal.subject],ensure_ascii=False,separators=(",",":")).encode("utf-8")
        return hmac.new(self.key,b"phantom-owner-account-v1\x00"+raw,hashlib.sha256).hexdigest()
    def _account(self,d,digest):
        row=d.execute("SELECT account_id,state FROM owner_accounts WHERE subject_digest=?",(digest,)).fetchone()
        if not row or row["state"]!="active":raise AccountScopeError("Owner account unavailable")
        return row["account_id"]
    def prepare_account(self,proof,*,owner_reviewed=False):
        """Synthetic/local prep only; no public handler calls this. Explicit creation gate."""
        if owner_reviewed is not True:raise AccountScopeError("Explicit owner account preparation required")
        digest=self._subject(proof)
        with self.db() as d:
            d.execute("BEGIN IMMEDIATE")
            row=d.execute("SELECT account_id,state FROM owner_accounts WHERE subject_digest=?",(digest,)).fetchone()
            if row:
                if row["state"]!="active":raise AccountScopeError("Owner account unavailable")
                return row["account_id"]
            ident=secrets.token_hex(24)
            d.execute("INSERT INTO owner_accounts VALUES(?,?,'active',?)",(ident,digest,int(time.time())))
            return ident
    def account_scope(self,proof):
        digest=self._subject(proof)
        with self.db() as d:return self._account(d,digest)
    def prepare_workspace(self,proof,*,owner_reviewed=False):
        if owner_reviewed is not True:raise AccountScopeError("Explicit owner workspace preparation required")
        digest=self._subject(proof)
        with self.db() as d:
            d.execute("BEGIN IMMEDIATE");account=self._account(d,digest);workspace=secrets.token_hex(24)
            d.execute("INSERT INTO owner_workspaces VALUES(?,?,?,'active')",(workspace,account,int(time.time())))
            return workspace
    def workspace_scope(self,proof,workspace_id):
        if not isinstance(workspace_id,str) or not re.fullmatch(r"[a-f0-9]{48}",workspace_id):
            raise AccountScopeError("Owner workspace unavailable")
        digest=self._subject(proof)
        with self.db() as d:
            d.execute("BEGIN");account=self._account(d,digest)
            row=d.execute("SELECT workspace_id FROM owner_workspaces WHERE workspace_id=? AND account_id=? AND state='active'",(workspace_id,account)).fetchone()
            if not row:raise AccountScopeError("Owner workspace unavailable")
            return {"account_id":account,"workspace_id":row["workspace_id"],"owner_authenticated_by_injected_verifier":True}
    def revoke_workspace(self,proof,workspace_id):
        digest=self._subject(proof)
        with self.db() as d:
            d.execute("BEGIN IMMEDIATE");account=self._account(d,digest)
            changed=d.execute("UPDATE owner_workspaces SET state='revoked' WHERE workspace_id=? AND account_id=? AND state='active'",(workspace_id,account)).rowcount
            if not changed:raise AccountScopeError("Owner workspace unavailable")
    def revoke_account(self,proof):
        digest=self._subject(proof)
        with self.db() as d:
            d.execute("BEGIN IMMEDIATE");account=self._account(d,digest)
            d.execute("UPDATE owner_accounts SET state='revoked' WHERE account_id=?",(account,))
            d.execute("UPDATE owner_workspaces SET state='revoked' WHERE account_id=?",(account,))
