---
name: ed-forum-ops
description: Use this skill when the user wants to read, search, export, create, edit, reply to, resolve, or delete Ed Discussion forum threads and comments through the saved browser session. It supports direct Ed discussion API operations such as thread listing, thread detail fetches, thread creation, thread edits, comment edits, answers, replies, acceptance toggles, stars, watches, and votes.
---

# Ed Forum Ops

Use this skill for Ed Discussion forum work when the user needs direct API-backed reads or writes from an authenticated saved session.

The preferred path is the bundled client:

`python3 ~/.codex/skills/ed-forum-ops/scripts/ed_forum_ops.py ...`

## When To Use

Use this skill when the user asks for any of the following:

- export or search an Ed forum
- read full thread bodies, answers, or comments
- create a new thread
- edit or delete a thread
- edit or delete a comment, answer, or reply
- add a comment or answer
- reply under an existing comment
- resolve or unresolve a question by accepting or unaccepting an answer
- star, watch, or vote on a thread

Do not use this skill for lesson slides or quiz submission.

## Workflow

1. Confirm the saved session exists at `~/.edstem-handsfree/storage_state.json`.
2. Use the client script with a course ID or thread ID.
3. For uncertain route changes, read [endpoints.md](references/endpoints.md).
4. Prefer the test board before using write commands in a live course.
5. For named-person reply requests, verify the exact full name, thread, and target comment before posting.
6. If the target is ambiguous or only a partial name is available, stop and ask for the thread link or the exact comment text instead of guessing.

## Common Commands

List thread summaries:

```bash
python3 ~/.codex/skills/ed-forum-ops/scripts/ed_forum_ops.py \
  list-threads --course-id 90465 --sort new
```

Export a forum:

```bash
python3 ~/.codex/skills/ed-forum-ops/scripts/ed_forum_ops.py \
  export --course-id 90465 --keyword "D3|D4|group project"
```

Read one thread:

```bash
python3 ~/.codex/skills/ed-forum-ops/scripts/ed_forum_ops.py \
  get-thread --thread-id 1234567
```

Create a thread:

```bash
python3 ~/.codex/skills/ed-forum-ops/scripts/ed_forum_ops.py \
  create-thread --course-id 22723 --title "test" --content "test"
```

Edit a thread:

```bash
python3 ~/.codex/skills/ed-forum-ops/scripts/ed_forum_ops.py \
  edit-thread --thread-id 1234567 --title "test 2"
```

Add a comment:

```bash
python3 ~/.codex/skills/ed-forum-ops/scripts/ed_forum_ops.py \
  add-comment --thread-id 1234567 --content "test"
```

Answer a thread automatically:

```bash
python3 ~/.codex/skills/ed-forum-ops/scripts/ed_forum_ops.py \
  answer-thread --thread-id 1234567 --content "test"
```

Add an answer and accept it:

```bash
python3 ~/.codex/skills/ed-forum-ops/scripts/ed_forum_ops.py \
  add-answer --thread-id 1234567 --content "test"

python3 ~/.codex/skills/ed-forum-ops/scripts/ed_forum_ops.py \
  accept-answer --comment-id 7654321
```

Unaccept an answer:

```bash
python3 ~/.codex/skills/ed-forum-ops/scripts/ed_forum_ops.py \
  unaccept-answer --comment-id 7654321
```

Reply to a comment:

```bash
python3 ~/.codex/skills/ed-forum-ops/scripts/ed_forum_ops.py \
  reply-comment --comment-id 7654321 --content "test"
```

Edit a comment:

```bash
python3 ~/.codex/skills/ed-forum-ops/scripts/ed_forum_ops.py \
  edit-comment --thread-id 1234567 --comment-id 7654321 --content "test 2"
```

Delete a comment:

```bash
python3 ~/.codex/skills/ed-forum-ops/scripts/ed_forum_ops.py \
  delete-comment --comment-id 7654321 --thread-id 1234567
```

Set watch state:

```bash
python3 ~/.codex/skills/ed-forum-ops/scripts/ed_forum_ops.py \
  watch --thread-id 1234567 --state watching
```

Toggle star or vote:

```bash
python3 ~/.codex/skills/ed-forum-ops/scripts/ed_forum_ops.py \
  star --thread-id 1234567

python3 ~/.codex/skills/ed-forum-ops/scripts/ed_forum_ops.py \
  upvote --thread-id 1234567
```

Delete a thread:

```bash
python3 ~/.codex/skills/ed-forum-ops/scripts/ed_forum_ops.py \
  delete-thread --thread-id 1234567
```

## Notes

- Authentication comes from the saved Ed browser session, not a standalone API key.
- The client uses the saved `authToken:us` value as the `x-token` header.
- Write commands should be treated as live actions.
- For named-person reply requests, first locate the exact comment or answer from that person and reply to that object, not the thread generally.
- Do not infer the target from a partial first name when multiple comments or multiple people could match. If there is any doubt, ask for disambiguation before posting.
- For question threads, the exposed resolution path is answer acceptance and unacceptance. No separate thread-level resolve endpoint was observed for this role.
- The confirmed endpoint and payload details live in [endpoints.md](references/endpoints.md).
