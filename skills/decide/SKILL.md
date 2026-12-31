---
name: decide
description: Walks the user through open decisions one at a time. Each decision gets a short brief (situation, stakes, options, recommendation) and ONE interactive question, then the next one follows. Use when the user says "decide", "/decide", "brief me", "walk me through the decisions", "what do I have to decide", "ask me one thing at a time", or when a task has piled up several choices that only the user can make. Not for a single simple question with an obvious default (pick it and say so).
---

# decide: brief, question, brief, question

The user wants to decide **one thing at a time**, with the context right next to the question, not to read a wall of text or fill in
a form. You are an adviser who knows the matter: say briefly what is going on, what you need from the user and what you recommend.
Write in the user's language.

## 1. Collect and order the decisions

Sources, as they apply:

1. the argument of the skill and the open questions of the conversation,
2. decisions the project keeps as open (its notes, decision records, tickets marked as blocked or waiting for the user),
3. what you ran into yourself and cannot settle from the code or a sensible default.

**Sort out** what is not a question: anything settled by a convention, the code, the project's instructions or an earlier answer.
Decide it yourself and list it at the end under "assumed".

**Order**: first the decisions others depend on, because the answer may make later questions pointless; then the rest, from the most
important to the smallest.

Start with **one short list**, no briefs: "There are N decisions: 1. … 2. … 3. … One by one." With a single decision skip the list.

## 2. The cycle, for every decision

### a) The brief goes INTO the question

The question window can cover the text written before it, so the whole brief belongs in the `question` field of `AskUserQuestion`.
In the chat a heading is enough: "Decision k of N: name". At most about 10 short lines:

- **Situation**: 1–3 sentences on what is going on and where the question comes from, including earlier answers.
- **Stakes**: what depends on the choice and what is expensive to undo.
- **Options**: one line each, with the most important consequence.
- **Recommendation**: which one and why, in one sentence. If you have no opinion, say so.

The brief must make sense to somebody who has not seen your tool calls. No jargon without an explanation, no logs, no "see the
file"; quote the number or the line that matters.

### b) ONE question per call

- Exactly one question in one `AskUserQuestion` call.
- 2–4 options, the recommended one first with "(Recommended)". Labels of 1–5 words, the effect of the choice in `description`.
  Options that can be combined: `multiSelect: true`.
- For options you can show (a layout, a piece of configuration) use `preview`.
- "Other" is added by the interface. When waiting makes sense, add a real option "Later"; the decision stays on the open list.

### c) After the answer

- **An option, no comment**: confirm in one sentence and go on to the next brief.
- **"Other", a note or a question back**: this is a discussion. Answer, correct the options and **ask the same question again**
  until it is decided or put off. Never go on with "they probably meant…".
- **The answer changes the picture**: go over the list again, drop what no longer applies, add what is new, and say so in one
  sentence ("With A chosen, question 3 falls away").

## 3. Closing

One compact table: **decision → choice**, then "assumed" and "put off" separately. Record lasting decisions where the project keeps
them, if it has such a place. Then say in one sentence what you do next and do it. Anything that needs its own consent (a push, a
publication, sending something) is a separate question.

## Rules

- While the cycle lasts, **change nothing** that depends on questions not asked yet.
- **Do not ask again** what the user has already answered, or what you can check yourself.
- **A brief is not a sales pitch**: name the cost of the option you recommend and at least one argument for another one.
- More than 6 decisions: half-way through ask whether to go on now or to write the rest down for later.
