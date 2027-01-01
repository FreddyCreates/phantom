"""Synthetic-only private account preparation, no live identity service."""
import concurrent.futures,tempfile,unittest
from pathlib import Path
from owner_account_scope import OwnerAccountDirectory,VerifiedOwnerSubject,AccountScopeError
class AccountTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
  self.a=object();self.b=object()
  def verified(proof):
   if proof is self.a:return VerifiedOwnerSubject("synthetic-owner-issuer","owner-A")
   if proof is self.b:return VerifiedOwnerSubject("synthetic-owner-issuer","owner-B")
   return None
  self.verify=verified;self.key=b"x"*32
  self.d=OwnerAccountDirectory(self.root/"private",verified,self.key)
 def tearDown(self):self.tmp.cleanup()
 def test_no_implicit_owner_authority_or_guest_conversion(self):
  for claim in ({"subject":"owner-A"},"phantom_demo="+"a"*64,None):
   with self.assertRaises(AccountScopeError):self.d.prepare_account(claim,owner_reviewed=True)
  with self.assertRaises(AccountScopeError):self.d.prepare_account(self.a)
  with self.assertRaises(AccountScopeError):self.d.account_scope(self.a)
  with self.d.db() as d:self.assertEqual(d.execute("SELECT count(*) FROM owner_accounts").fetchone()[0],0)
 def test_concurrent_owner_scope_isolation_revoke_and_reopen(self):
  with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:ids=list(pool.map(lambda _:self.d.prepare_account(self.a,owner_reviewed=True),range(4)))
  self.assertEqual(len(set(ids)),1)
  accountB=self.d.prepare_account(self.b,owner_reviewed=True);self.assertNotEqual(ids[0],accountB)
  workspace=self.d.prepare_workspace(self.a,owner_reviewed=True)
  self.assertEqual(self.d.workspace_scope(self.a,workspace)["account_id"],ids[0])
  with self.assertRaises(AccountScopeError):self.d.workspace_scope(self.b,workspace)
  with self.assertRaises(AccountScopeError):self.d.revoke_workspace(self.b,workspace)
  reopened=OwnerAccountDirectory(self.root/"private",self.verify,self.key)
  self.assertEqual(reopened.workspace_scope(self.a,workspace)["workspace_id"],workspace)
  with reopened.db() as d:self.assertNotIn("owner-A",str([tuple(r) for r in d.execute("SELECT * FROM owner_accounts")]))
  reopened.revoke_workspace(self.a,workspace)
  with self.assertRaises(AccountScopeError):reopened.workspace_scope(self.a,workspace)
  second=reopened.prepare_workspace(self.a,owner_reviewed=True);reopened.revoke_account(self.a)
  with self.assertRaises(AccountScopeError):reopened.workspace_scope(self.a,second)
  with self.assertRaises(AccountScopeError):reopened.prepare_account(self.a,owner_reviewed=True)
  self.assertEqual(reopened.account_scope(self.b),accountB)
 def test_guest_db_and_missing_verified_adapter_refused(self):
  guest=self.root/"guest";guest.mkdir(mode=0o700);(guest/"judge-demo.sqlite").touch()
  with self.assertRaises(AccountScopeError):OwnerAccountDirectory(guest,self.verify,self.key)
  with self.assertRaises(AccountScopeError):OwnerAccountDirectory(self.root/"missing",None,self.key)
if __name__=="__main__":unittest.main()
