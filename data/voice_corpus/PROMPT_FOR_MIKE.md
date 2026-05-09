# Voice corpus — what goes in this folder

**Purpose:** condition the Synthesizer agent on **Mike's outbound writing voice**, so the follow-up email it drafts at the end of the demo sounds like Mike, not like an LLM.

## What to grab

6–10 emails from your **Sent folder** — the ones *you wrote*, going *outbound* to customers. Mix:
- Cold replies (you responding to an inbound)
- Follow-up nudges
- Objection handling
- Meeting follow-ups
- "Bumping this" emails

**NOT:** customer emails *to* you. Those are inbound voice — wrong direction. The LH Widget reference corpus at `data/lh_widget_universe.md` already has plenty of inbound texture.

## Anonymization prompt — paste this into ChatGPT/Claude

```
You are scrubbing identifying information from a sales email.

INPUT: a real sent email from a sales rep.

OUTPUT: the same email, with these substitutions ONLY:
  - Customer first name → $CUSTOMER
  - Customer company name → $CUSTOMER_COMPANY
  - Product name (band24, GeminiTalk, etc.) → $PRODUCT
  - Dollar amounts → $REDACTED
  - Phone numbers → $REDACTED
  - Email addresses → $REDACTED
  - Specific dates → $DATE
  - URLs to non-public resources → $URL

DO NOT:
  - Fix grammar, spelling, or punctuation
  - Smooth awkward sentences
  - Tighten verbose passages
  - Reorder sentences
  - Add or remove paragraph breaks
  - Change vocabulary, even slightly
  - Improve subject lines

The output should read AS ROUGH OR AS SMOOTH as the input — only proper nouns and identifiers change. If you find yourself wanting to "improve" something, stop. Preserve the rep's voice exactly.

Return only the scrubbed email body. No commentary.
```

## Output

Save as plain `.txt` files:
```
data/voice_corpus/email_01.txt
data/voice_corpus/email_02.txt
...
```

One email per file, ~150–400 words each.

## Sanity check

After running all of them through the prompt, eyeball 2 outputs against their originals. If the LLM-output reads **smoother / more polished / tighter** than the original, it cheated — re-run with a stronger preservation prompt or a different model. The rough edges are *the entire point*.
