# Vital CareBot

## Local mode

The public widget lives on `/book/<clinic-slug>/`. It uses published, non-internal FAQs for that organisation, with conservative keyword/fuzzy matching and an explicit fallback to reception. Unknown questions do not invent clinic policies. Booking guidance opens the real form, uses real slot availability and writes a Requested appointment. Handover captures minimal contact details and appears in the staff inbox. It is a deterministic local assistant, not a paid language-model imitation.

Add/review FAQ entries in **Knowledge base**. Entries include category, language, publication/internal flags, editor, revision and review timestamp. Review the answer in the staff form before publishing; test its questions on the public page afterwards. Version is a revision counter; full historical FAQ text diff/version restoration is not implemented.

English, Urdu and Roman Urdu examples are seeded. Messages use Unicode and automatic RTL direction; a local DejaVu font is included. Matching is curated and does not promise perfect translation. Administrative screenshots and sample data are fictional.

The bot does not diagnose, prescribe, assess urgency, interpret tests or access clinical notes. Medical queries use the clinic-approved emergency notice and handover. The local medical keyword guard is supplementary; there is no general medical reasoning engine.

## Optional AI explanation

Set server-side `AI_API_KEY` and an available `AI_MODEL`, then enable the clinic's live FAQ explanation setting. The adapter uses Anthropic's Messages API with a 10-second timeout and a configurable per-clinic daily call limit (default 100). Only the selected approved public answer is sent externally. It does not send the raw user question, phone number, transcript, clinical note or full patient record.

No model tool calls are enabled. The model cannot create bookings, call SQL, browse URLs, change roles or execute code. Booking and other mutations remain explicit validated server forms. The approved answer remains visible alongside any optional restatement, and API failure falls back to the approved local answer. Do not publish an unreviewed FAQ containing instructions or sensitive data. Model explanations still need operational monitoring.

Live-provider billing/delivery was **NOT RUN**; tests mock the adapter. Configure a currently available model from the provider account instead of copying an obsolete model identifier. Reference: https://github.com/anthropics/anthropic-sdk-python and https://platform.claude.com/docs/en/api/messages .

Transcripts are separate from clinical notes. The public session is bound to its browser session and clinic; staff handovers are restricted to owner/reception. Each session is capped at 200 messages; chat requests are rate-limited. `CHAT_RETENTION_DAYS` defaults to 30; schedule `purge_transient --apply` after reviewing retention. Open/assigned handovers are retained until resolved.
