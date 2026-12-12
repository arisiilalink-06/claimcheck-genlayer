# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }
from genlayer import *

import json
from dataclasses import dataclass

VERDICTS = ("SUPPORTED", "REFUTED", "UNVERIFIABLE")


@allow_storage
@dataclass
class Claim:
    claim: str
    source_url: str
    submitter: Address
    verdict: str
    reasoning: str
    appealed: bool
    appeal_url: str


class ClaimCheck(gl.Contract):
    """
    ClaimCheck: on-chain fact-checking with a full resolution lifecycle.

    Anyone submits a factual claim plus a source URL. Validators fetch the
    source and an LLM judges whether the source supports the claim. The
    verdict (SUPPORTED / REFUTED / UNVERIFIABLE) and a short reasoning are
    stored on-chain. The submitter may appeal once with a second source URL,
    which triggers a fresh judgment that replaces the verdict. Public stats
    track totals per verdict.
    """

    claims: DynArray[Claim]
    total_claims: u256
    supported_count: u256
    refuted_count: u256
    unverifiable_count: u256
    appeal_count: u256

    def __init__(self):
        self.total_claims = u256(0)
        self.supported_count = u256(0)
        self.refuted_count = u256(0)
        self.unverifiable_count = u256(0)
        self.appeal_count = u256(0)

    # ---------- internal judgment ----------

    def _judge(self, claim_text: str, source_url: str) -> tuple[str, str]:
        def leader_fn() -> str:
            try:
                response = gl.nondet.web.get(source_url)
                body = response.body.decode("utf-8", errors="ignore")
            except Exception:
                body = ""
            body = body[:6000]
            prompt = f"""You are a strict fact-checking judge.

CLAIM: {claim_text}

SOURCE CONTENT (fetched from {source_url}):
{body}

Decide whether the SOURCE CONTENT supports the CLAIM:
- "SUPPORTED" if the source clearly confirms the claim.
- "REFUTED" if the source clearly contradicts the claim.
- "UNVERIFIABLE" if the source is empty, unreachable, off-topic, or does not settle the claim.

Respond ONLY with JSON in exactly this format:
{{"verdict": "SUPPORTED" or "REFUTED" or "UNVERIFIABLE", "reasoning": "one or two short sentences citing the source"}}
No other words, no markdown, only parseable JSON."""
            res = gl.nondet.exec_prompt(prompt)
            backticks = "``" + "`"
            res = res.replace(backticks + "json", "").replace(backticks, "").strip()
            dat = json.loads(res)
            verdict = str(dat.get("verdict", "UNVERIFIABLE")).upper()
            if verdict not in VERDICTS:
                verdict = "UNVERIFIABLE"
            reasoning = str(dat.get("reasoning", ""))[:500]
            return json.dumps({"verdict": verdict, "reasoning": reasoning})

        def validator_fn(leaders_res) -> bool:
            if not isinstance(leaders_res, gl.vm.Return):
                return False
            try:
                leader = json.loads(leaders_res.calldata)
                mine = json.loads(leader_fn())
            except Exception:
                return False
            # Validators must agree on the verdict; reasoning may differ.
            return leader.get("verdict") == mine.get("verdict")

        raw = gl.vm.run_nondet_unsafe(leader_fn, validator_fn)
        dat = json.loads(raw)
        return dat["verdict"], dat["reasoning"]

    def _apply_verdict(self, verdict: str, delta: int) -> None:
        if verdict == "SUPPORTED":
            self.supported_count = u256(int(self.supported_count) + delta)
        elif verdict == "REFUTED":
            self.refuted_count = u256(int(self.refuted_count) + delta)
        else:
            self.unverifiable_count = u256(int(self.unverifiable_count) + delta)

    # ---------- public write methods ----------

    @gl.public.write
    def submit_claim(self, claim_text: str, source_url: str) -> u256:
        claim_text = claim_text.strip()
        source_url = source_url.strip()
        assert 0 < len(claim_text) <= 300, "claim must be 1-300 characters"
        assert source_url.startswith("http://") or source_url.startswith("https://"), "source_url must be an http(s) URL"
        assert len(source_url) <= 2048, "source_url too long"

        verdict, reasoning = self._judge(claim_text, source_url)

        self.claims.append(
            Claim(
                claim=claim_text,
                source_url=source_url,
                submitter=gl.message.sender_address,
                verdict=verdict,
                reasoning=reasoning,
                appealed=False,
                appeal_url="",
            )
        )
        self.total_claims = u256(int(self.total_claims) + 1)
        self._apply_verdict(verdict, 1)
        return u256(len(self.claims) - 1)

    @gl.public.write
    def appeal_claim(self, claim_id: u256, appeal_url: str) -> str:
        appeal_url = appeal_url.strip()
        idx = int(claim_id)
        assert 0 <= idx < len(self.claims), "claim not found"
        assert appeal_url.startswith("http://") or appeal_url.startswith("https://"), "appeal_url must be an http(s) URL"
        assert len(appeal_url) <= 2048, "appeal_url too long"

        entry = self.claims[idx]
        assert entry.submitter == gl.message.sender_address, "only the submitter may appeal"
        assert not entry.appealed, "claim already appealed"

        new_verdict, new_reasoning = self._judge(entry.claim, appeal_url)

        self._apply_verdict(entry.verdict, -1)
        self._apply_verdict(new_verdict, 1)
        entry.verdict = new_verdict
        entry.reasoning = new_reasoning
        entry.appealed = True
        entry.appeal_url = appeal_url
        self.claims[idx] = entry
        self.appeal_count = u256(int(self.appeal_count) + 1)
        return new_verdict

    # ---------- public view methods ----------

    @gl.public.view
    def get_claim(self, claim_id: u256) -> str:
        idx = int(claim_id)
        assert 0 <= idx < len(self.claims), "claim not found"
        c = self.claims[idx]
        return json.dumps(
            {
                "claim_id": idx,
                "claim": c.claim,
                "source_url": c.source_url,
                "submitter": str(c.submitter),
                "verdict": c.verdict,
                "reasoning": c.reasoning,
                "appealed": c.appealed,
                "appeal_url": c.appeal_url,
            }
        )

    @gl.public.view
    def get_stats(self) -> str:
        return json.dumps(
            {
                "total_claims": int(self.total_claims),
                "supported": int(self.supported_count),
                "refuted": int(self.refuted_count),
                "unverifiable": int(self.unverifiable_count),
                "appeals": int(self.appeal_count),
            }
        )

    @gl.public.view
    def get_total_claims(self) -> u256:
        return self.total_claims
