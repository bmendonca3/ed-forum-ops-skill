# Ed Forum Endpoints

Verified against Ed Discussion on March 9, 2026 with a saved authenticated session from `~/.edstem-handsfree/storage_state.json`.

## Auth

- Read `authToken:us` from the `https://edstem.org` localStorage section in the saved storage state.
- Send that token in the `x-token` header.
- Use standard browser-like `origin`, `referer`, `accept`, and `user-agent` headers.

## Confirmed Endpoints

List threads for a course:

- `GET /api/courses/{course_id}/threads?limit={n}&sort={new|active|unanswered}&offset={n}`

Read one thread with answers and comments:

- `GET /api/threads/{thread_id}?view=1`

Create a thread:

- `POST /api/courses/{course_id}/threads`
- Body:

```json
{
  "thread": {
    "type": "question",
    "title": "test",
    "category": "Class Discussion",
    "subcategory": "",
    "subsubcategory": "",
    "content": "<document version=\"2.0\"><paragraph>test</paragraph></document>",
    "is_pinned": false,
    "is_private": false,
    "is_anonymous": false,
    "is_megathread": false,
    "anonymous_comments": false
  }
}
```

Edit a thread:

- `PUT /api/threads/{thread_id}`
- Body uses the same `thread` shape as create.

Delete a thread:

- `DELETE /api/threads/{thread_id}`

Edit a comment, answer, or reply:

- `PUT /api/comments/{comment_id}`
- Body:

```json
{
  "comment": {
    "content": "<document version=\"2.0\"><paragraph>test 2</paragraph></document>",
    "is_private": false,
    "is_anonymous": false
  }
}
```

Delete a comment, answer, or reply:

- `DELETE /api/comments/{comment_id}`

Add a top-level comment:

- `POST /api/threads/{thread_id}/comments`
- Body:

```json
{
  "comment": {
    "type": "comment",
    "content": "<document version=\"2.0\"><paragraph>test</paragraph></document>",
    "is_private": false,
    "is_anonymous": false
  }
}
```

Add an answer:

- `POST /api/threads/{thread_id}/comments`
- Body is the same as comment creation, but `type` is `"answer"`.

Reply under an existing comment:

- `POST /api/comments/{comment_id}/comments`
- Body uses the same `comment` shape as a top-level comment.

Accept an answer:

- `POST /api/comments/{comment_id}/accept`

Unaccept an answer:

- `POST /api/comments/{comment_id}/unaccept`

Star or unstar a thread:

- `POST /api/threads/{thread_id}/star`
- `POST /api/threads/{thread_id}/unstar`

Watch state:

- `POST /api/threads/{thread_id}/watch`
- Body values:
  - `{"state": true}` for watching
  - `{"state": null}` for not watching
  - `{"state": false}` for ignoring

Vote or remove a vote:

- `POST /api/threads/{thread_id}/upvote`
- `POST /api/threads/{thread_id}/unvote`

Mark a thread as read:

- `POST /api/threads/{thread_id}/read`

## Notes

- Course `22723` was used as the safe board for write verification.
- Direct `x-token` requests worked for read and write operations.
- A copied bearer token was not needed.
- For this course role, no separate thread-level resolve or close endpoint was exposed beyond answer accept and unaccept.
