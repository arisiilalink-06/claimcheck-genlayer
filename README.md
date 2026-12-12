# ClaimCheck — On-Chain Fact-Checking

**Contract (Studionet):** `0x61Dd372B7A64a7f8E81a7f0F7400cB75A4bd6546`
**Explorer:** https://explorer-studio.genlayer.com

## What it does

ClaimCheck is an Intelligent Contract that fact-checks claims on-chain with a full resolution lifecycle:

1. Anyone submits a factual claim plus a source URL (`submit_claim`).
2. GenLayer validators fetch the source live and an LLM judges whether the source supports the claim: **SUPPORTED**, **REFUTED**, or **UNVERIFIABLE**. The verdict and a short source-citing reasoning are stored on-chain.
3. The submitter may **appeal once** with a second source URL (`appeal_claim`), which triggers a fresh judgment that replaces the verdict.
4. Public stats (`get_stats`) track totals per verdict and appeal count.

## How consensus works

Judgment runs in a nondeterministic block (`gl.nondet.web.get` + `gl.nondet.exec_prompt`) wrapped in `gl.vm.run_nondet_unsafe` with a custom validator function: validators independently re-run the fetch + judgment and must agree on the **verdict** (reasoning text may differ). Storage writes happen only after consensus, in deterministic context.

## Methods

| Method | Description |
|---|---|
| `submit_claim(claim_text, source_url)` | Submit a claim, returns its claim ID |
| `appeal_claim(claim_id, appeal_url)` | One appeal by the submitter with a second source; returns the new verdict |
| `get_claim(claim_id)` | Full claim record as JSON |
| `get_stats()` | Aggregate stats as JSON |
| `get_total_claims()` | Total claims submitted |

## Live proof (Studionet)

- Deploy tx: `0x6707ae0f8b184c9bf7b24bbf5a16cbf279b6c81f0014fcff2d384a868ef1ad8e`
- Submit tx: `0xaf371b67e36ecaf65a0d9377ae34f49f1276744e982fa91608ec5be76c362663` — claim "Bitcoin was created in 2008" with the Wikipedia article URL → **UNVERIFIABLE** (fetched page content was metadata-heavy and did not settle 2008 vs 2009)
- Appeal tx: `0x95ec93a56b7eb9cf96d211f75637344d63733ee54b73de2662a69b4d99e39c12` — appeal with the Wikipedia REST summary API → **SUPPORTED** ("bitcoin was invented in 2008 when Satoshi Nakamoto published the white paper")

The appeal flipping UNVERIFIABLE → SUPPORTED demonstrates the full lifecycle: submission, judgment, appeal, re-judgment, and stats accounting (supported 1, appeals 1).

## Roadmap

- Multi-source judging (aggregate several sources before a final verdict)
- Stake-weighted claims (submitters stake GEN; frivolous claims lose stake)
- Submitter reputation based on historical verdict accuracy
- Deploy to Testnet Clarke once its GenLayer node RPC is published

## Run it

Deploy `claim_check.py` in GenLayer Studio (Studionet) or with genlayer-js:

```js
const hash = await client.deployContract({ code, args: [] });
```
