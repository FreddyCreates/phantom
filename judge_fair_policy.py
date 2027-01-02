"""Reviewed guest-only shared capacity policy; not a model or account limit.

Costs in integer micro-USD, derived from the existing global budget/admission
limit without increasing either. Never use for production account billing.
"""
from dataclasses import dataclass

DEFAULT_FAIR_SHARES=4
MIN_FAIR_SHARES=4
MAX_FAIR_SHARES=64
POLICY_VERSION="fair-judge-v1"

def committed_chat_cost_sql():
    """Only terminal verified settlements release part of the initial hold.
    Uncertain/interrupted/active/invalid rows retain their entire reserve.
    Voice's provider cost is not verified; its ledger retains full reserve.
    """
    return ("CASE WHEN state IN ('complete','unavailable') AND typeof(settled)='integer' "
            "AND settled>=0 AND settled<=reserve AND json_valid(receipt) "
            "THEN CASE WHEN json_type(receipt,'$.micro_usd')='integer' "
            "AND json_extract(receipt,'$.micro_usd')=settled "
            "AND json_extract(receipt,'$.provider')='Meta Model API' "
            "AND json_extract(receipt,'$.model')='muse-spark-1.3' "
            "THEN settled ELSE reserve END ELSE reserve END")

@dataclass(frozen=True)
class FairJudgePolicy:
    shares:int
    total_budget_micro_usd:int
    total_admissions:int

    def __post_init__(self):
        if (type(self.shares) is not int or not MIN_FAIR_SHARES<=self.shares<=MAX_FAIR_SHARES
            or type(self.total_budget_micro_usd) is not int or not 0<self.total_budget_micro_usd<=5_000_000
            or type(self.total_admissions) is not int or not 0<self.total_admissions<=250):
            raise ValueError("Invalid reviewed guest policy. Shared global budget cannot increase.")

    @property
    def guest_cost_cap(self):return self.total_budget_micro_usd//self.shares
    @property
    def guest_admission_cap(self):return self.total_admissions//self.shares

    @property
    def identity(self):
        return (POLICY_VERSION,self.shares,self.total_budget_micro_usd,self.total_admissions)

def _existing(d):
    if not d.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='judge_fair_policy'").fetchone():return None
    row=d.execute("SELECT version,shares,total_budget,total_admissions FROM judge_fair_policy WHERE id=1").fetchone()
    return tuple(row) if row else None

def verify_existing_policy(d,policy):
    """Read-only preflight before restoring/recovering a prior judge database."""
    row=_existing(d)
    if row is not None and (policy is None or row!=policy.identity):
        raise ValueError("Judge database uses another pinned fair policy. Preserve it; changing the policy needs a separately reviewed migration.")

def install_policy(d,policy):
    """Caller holds same SQLite transaction. No ledger rows or costs reset."""
    verify_existing_policy(d,policy)
    if policy is not None:
        d.execute("""CREATE TABLE IF NOT EXISTS judge_fair_policy(
          id INTEGER PRIMARY KEY CHECK(id=1), version TEXT NOT NULL, shares INTEGER NOT NULL,
          total_budget INTEGER NOT NULL,total_admissions INTEGER NOT NULL)""")
        d.execute("INSERT OR IGNORE INTO judge_fair_policy VALUES(1,?,?,?,?)",policy.identity)
        verify_existing_policy(d,policy)

def reservable(guest_admissions_remaining,guest_cost_remaining,global_admissions_remaining,global_cost_remaining,reserve):
    """Maximum currently reservable full holds, not a lifetime or model quota."""
    if type(reserve) is not int or reserve<=0:raise ValueError("Invalid model reserve")
    return max(0,min(guest_admissions_remaining,guest_cost_remaining//reserve,
                     global_admissions_remaining,global_cost_remaining//reserve))
