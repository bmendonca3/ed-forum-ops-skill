#!/usr/bin/env python3
"""Read and write Ed Discussion forum data using a saved browser session."""

from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from html import escape
from pathlib import Path
from typing import Any
from urllib import error, request


DEFAULT_STORAGE_STATE = Path.home() / ".edstem-handsfree" / "storage_state.json"


def slug_now() -> str:
    return datetime.now().strftime("%Y-%m-%d_%H-%M-%S")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def strip_text(value: Any) -> str:
    if value is None:
        return ""
    text = str(value)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def build_document(text: str) -> str:
    parts = [line.strip() for line in text.splitlines() if line.strip()]
    if not parts:
        parts = [text.strip() or ""]
    paragraphs = "".join(f"<paragraph>{escape(part)}</paragraph>" for part in parts)
    return f'<document version="2.0">{paragraphs}</document>'


def is_document_xml(text: str) -> bool:
    value = text.strip()
    return value.startswith("<document") and value.endswith("</document>")


def load_token(storage_state: Path) -> str:
    state = json.loads(storage_state.read_text(encoding="utf-8"))
    for origin in state.get("origins", []):
        if origin.get("origin") != "https://edstem.org":
            continue
        fallback = ""
        for item in origin.get("localStorage", []):
            name = item.get("name")
            value = item.get("value") or ""
            if name == "authToken:us":
                return value
            if name == "authToken":
                fallback = value
        if fallback:
            return fallback
    return ""


class EdClient:
    def __init__(self, token: str):
        self.token = token

    def _headers(self, referer: str, json_body: bool = False) -> dict[str, str]:
        headers = {
            "x-token": self.token,
            "accept": "application/json, text/plain, */*",
            "origin": "https://edstem.org",
            "referer": referer,
            "user-agent": "Mozilla/5.0",
        }
        if json_body:
            headers["content-type"] = "application/json"
        return headers

    def request(
        self,
        method: str,
        url: str,
        referer: str,
        payload: dict[str, Any] | None = None,
    ) -> Any:
        data = None
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
        req = request.Request(
            url,
            data=data,
            method=method,
            headers=self._headers(referer, json_body=(payload is not None)),
        )
        try:
            with request.urlopen(req, timeout=60) as resp:
                body = resp.read()
                if not body:
                    return {"status": resp.status}
                return json.loads(body.decode("utf-8"))
        except error.HTTPError as exc:
            message = exc.read().decode("utf-8", errors="replace")
            raise SystemExit(f"{method} {url} -> {exc.code}: {message}") from exc

    def list_threads(self, course_id: int, sort_key: str, page_size: int) -> list[dict[str, Any]]:
        threads: list[dict[str, Any]] = []
        offset = 0
        referer = f"https://edstem.org/us/courses/{course_id}/discussion"
        while True:
            url = (
                f"https://us.edstem.org/api/courses/{course_id}/threads"
                f"?limit={page_size}&sort={sort_key}&offset={offset}"
            )
            payload = self.request("GET", url, referer)
            batch = payload.get("threads", [])
            if not isinstance(batch, list) or not batch:
                break
            threads.extend(batch)
            if len(batch) < page_size:
                break
            offset += len(batch)
        return threads

    def get_thread(self, thread_id: int) -> dict[str, Any]:
        return self.request(
            "GET",
            f"https://us.edstem.org/api/threads/{thread_id}?view=1",
            f"https://edstem.org/us/courses/0/discussion/{thread_id}",
        )

    def create_thread(
        self,
        course_id: int,
        title: str,
        content: str,
        category: str,
        thread_type: str,
        is_private: bool,
        is_anonymous: bool,
    ) -> dict[str, Any]:
        payload = {
            "thread": {
                "type": thread_type,
                "title": title,
                "category": category,
                "subcategory": "",
                "subsubcategory": "",
                "content": build_document(content),
                "is_pinned": False,
                "is_private": is_private,
                "is_anonymous": is_anonymous,
                "is_megathread": False,
                "anonymous_comments": False,
            }
        }
        return self.request(
            "POST",
            f"https://us.edstem.org/api/courses/{course_id}/threads",
            f"https://edstem.org/us/courses/{course_id}/discussion/new",
            payload,
        )

    def edit_thread(
        self,
        thread_id: int,
        title: str | None,
        content: str | None,
        category: str | None,
        thread_type: str | None,
        is_private: bool | None,
        is_anonymous: bool | None,
    ) -> dict[str, Any]:
        current = self.get_thread(thread_id)["thread"]
        payload = {
            "thread": {
                "type": thread_type or current.get("type") or "question",
                "title": title if title is not None else current.get("title") or "",
                "category": category if category is not None else current.get("category") or "Class Discussion",
                "subcategory": current.get("subcategory") or "",
                "subsubcategory": current.get("subsubcategory") or "",
                "content": build_document(content) if content is not None else current.get("content") or build_document(""),
                "is_pinned": bool(current.get("is_pinned")),
                "is_private": is_private if is_private is not None else bool(current.get("is_private")),
                "is_anonymous": is_anonymous if is_anonymous is not None else bool(current.get("is_anonymous")),
                "is_megathread": bool(current.get("is_megathread")),
                "anonymous_comments": bool(current.get("anonymous_comments")),
            }
        }
        return self.request(
            "PUT",
            f"https://us.edstem.org/api/threads/{thread_id}",
            f"https://edstem.org/us/courses/0/discussion/{thread_id}",
            payload,
        )

    def delete_thread(self, thread_id: int) -> dict[str, Any]:
        return self.request(
            "DELETE",
            f"https://us.edstem.org/api/threads/{thread_id}",
            f"https://edstem.org/us/courses/0/discussion/{thread_id}",
        )

    def add_comment(self, thread_id: int, comment_type: str, content: str, is_private: bool, is_anonymous: bool) -> dict[str, Any]:
        payload = {
            "comment": {
                "type": comment_type,
                "content": build_document(content),
                "is_private": is_private,
                "is_anonymous": is_anonymous,
            }
        }
        return self.request(
            "POST",
            f"https://us.edstem.org/api/threads/{thread_id}/comments",
            f"https://edstem.org/us/courses/0/discussion/{thread_id}",
            payload,
        )

    def edit_comment(
        self,
        comment_id: int,
        thread_id: int,
        content: str,
        is_private: bool | None,
        is_anonymous: bool | None,
    ) -> dict[str, Any]:
        current = find_comment_in_thread(self.get_thread(thread_id).get("thread", {}), comment_id)
        if current is None:
            raise SystemExit(f"Comment {comment_id} was not found in thread {thread_id}.")
        payload = {
            "comment": {
                "content": build_document(content) if not is_document_xml(content) else content,
                "is_private": is_private if is_private is not None else bool(current.get("is_private")),
                "is_anonymous": is_anonymous if is_anonymous is not None else bool(current.get("is_anonymous")),
            }
        }
        return self.request(
            "PUT",
            f"https://us.edstem.org/api/comments/{comment_id}",
            f"https://edstem.org/us/courses/0/discussion/{thread_id}",
            payload,
        )

    def delete_comment(self, comment_id: int, thread_id: int | None = None) -> dict[str, Any]:
        referer = (
            f"https://edstem.org/us/courses/0/discussion/{thread_id}"
            if thread_id is not None
            else "https://edstem.org/us/courses/0/discussion/0"
        )
        return self.request(
            "DELETE",
            f"https://us.edstem.org/api/comments/{comment_id}",
            referer,
        )

    def reply_comment(self, comment_id: int, content: str, is_private: bool, is_anonymous: bool) -> dict[str, Any]:
        payload = {
            "comment": {
                "type": "comment",
                "content": build_document(content),
                "is_private": is_private,
                "is_anonymous": is_anonymous,
            }
        }
        return self.request(
            "POST",
            f"https://us.edstem.org/api/comments/{comment_id}/comments",
            f"https://edstem.org/us/courses/0/discussion/0",
            payload,
        )

    def accept_answer(self, comment_id: int) -> dict[str, Any]:
        return self.request(
            "POST",
            f"https://us.edstem.org/api/comments/{comment_id}/accept",
            f"https://edstem.org/us/courses/0/discussion/0",
        )

    def unaccept_answer(self, comment_id: int) -> dict[str, Any]:
        return self.request(
            "POST",
            f"https://us.edstem.org/api/comments/{comment_id}/unaccept",
            f"https://edstem.org/us/courses/0/discussion/0",
        )

    def star(self, thread_id: int, enable: bool) -> dict[str, Any]:
        action = "star" if enable else "unstar"
        return self.request(
            "POST",
            f"https://us.edstem.org/api/threads/{thread_id}/{action}",
            f"https://edstem.org/us/courses/0/discussion/{thread_id}",
        )

    def watch(self, thread_id: int, state: bool | None) -> dict[str, Any]:
        return self.request(
            "POST",
            f"https://us.edstem.org/api/threads/{thread_id}/watch",
            f"https://edstem.org/us/courses/0/discussion/{thread_id}",
            {"state": state},
        )

    def vote(self, thread_id: int, enable: bool) -> dict[str, Any]:
        action = "upvote" if enable else "unvote"
        return self.request(
            "POST",
            f"https://us.edstem.org/api/threads/{thread_id}/{action}",
            f"https://edstem.org/us/courses/0/discussion/{thread_id}",
        )


def matches_filters(thread: dict[str, Any], category: str | None, keyword_re: re.Pattern[str] | None) -> bool:
    if category and str(thread.get("category", "")).lower() != category.lower():
        return False
    if keyword_re is None:
        return True
    haystack = " ".join(
        [
            str(thread.get("title", "")),
            strip_text(thread.get("document") or thread.get("content")),
            str(thread.get("category", "")),
            str(thread.get("subcategory", "")),
            str(thread.get("subsubcategory", "")),
        ]
    )
    return bool(keyword_re.search(haystack))


def iter_comments(container: dict[str, Any]) -> list[dict[str, Any]]:
    comments: list[dict[str, Any]] = []
    for item in container.get("comments", []) or []:
        if isinstance(item, dict):
            comments.append(item)
            comments.extend(iter_comments(item))
    for item in container.get("answers", []) or []:
        if isinstance(item, dict):
            comments.append(item)
            comments.extend(iter_comments(item))
    return comments


def find_comment_in_thread(thread: dict[str, Any], comment_id: int) -> dict[str, Any] | None:
    for item in iter_comments(thread):
        if int(item.get("id") or 0) == comment_id:
            return item
    return None


def summarize_thread(thread: dict[str, Any]) -> dict[str, Any]:
    answers = thread.get("answers", [])
    comments = thread.get("comments", [])
    course_id = thread.get("course_id") or 0
    thread_id = thread.get("id")
    return {
        "id": thread_id,
        "title": thread.get("title"),
        "category": thread.get("category"),
        "subcategory": thread.get("subcategory"),
        "type": thread.get("type"),
        "created_at": thread.get("created_at"),
        "updated_at": thread.get("updated_at"),
        "reply_count": thread.get("reply_count"),
        "comment_count": len(comments) if isinstance(comments, list) else 0,
        "answer_count": len(answers) if isinstance(answers, list) else 0,
        "is_answered": thread.get("is_answered"),
        "is_private": thread.get("is_private"),
        "url": f"https://edstem.org/us/courses/{course_id}/discussion/{thread_id}",
        "document": strip_text(thread.get("document") or thread.get("content"))[:2000],
    }


def write_export(
    out_dir: Path,
    course_id: int,
    sort_key: str,
    category: str | None,
    keyword: str | None,
    summaries: list[dict[str, Any]],
    details: list[dict[str, Any]],
) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    ts = slug_now()
    json_path = out_dir / f"ed_forum_export_{course_id}_{ts}.json"
    md_path = out_dir / f"ed_forum_export_{course_id}_{ts}.md"
    payload = {
        "generatedAt": utc_now(),
        "courseId": course_id,
        "sort": sort_key,
        "categoryFilter": category,
        "keywordFilter": keyword,
        "threadCount": len(summaries),
        "threads": details,
    }
    json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    lines = [
        "# Ed Forum Export",
        "",
        f"- Generated: {payload['generatedAt']}",
        f"- Course ID: {course_id}",
        f"- Sort: {sort_key}",
        f"- Category filter: {category or '(none)'}",
        f"- Keyword filter: {keyword or '(none)'}",
        f"- Thread count: {len(summaries)}",
        "",
        "## Threads",
        "",
    ]
    for item in summaries:
        lines.append(
            f"- [{item['category']}] {item['title']} -> {item['url']} "
            f"(replies={item['reply_count']}, comments={item['comment_count']}, answers={item['answer_count']})"
        )
    md_path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    return json_path, md_path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Direct Ed forum operations using a saved browser session.")
    parser.add_argument("--storage-state", default=str(DEFAULT_STORAGE_STATE))
    sub = parser.add_subparsers(dest="command", required=True)

    list_cmd = sub.add_parser("list-threads", help="List thread summaries for a course.")
    list_cmd.add_argument("--course-id", type=int, required=True)
    list_cmd.add_argument("--sort", default="new", choices=["new", "active", "unanswered"])
    list_cmd.add_argument("--page-size", type=int, default=100)
    list_cmd.add_argument("--category")
    list_cmd.add_argument("--keyword")

    export_cmd = sub.add_parser("export", help="Export thread details for a course.")
    export_cmd.add_argument("--course-id", type=int, required=True)
    export_cmd.add_argument("--sort", default="new", choices=["new", "active", "unanswered"])
    export_cmd.add_argument("--page-size", type=int, default=100)
    export_cmd.add_argument("--category")
    export_cmd.add_argument("--keyword")
    export_cmd.add_argument("--out-dir", default="output/audits")

    get_cmd = sub.add_parser("get-thread", help="Fetch one thread with comments and answers.")
    get_cmd.add_argument("--thread-id", type=int, required=True)

    create_cmd = sub.add_parser("create-thread", help="Create a thread.")
    create_cmd.add_argument("--course-id", type=int, required=True)
    create_cmd.add_argument("--title", required=True)
    create_cmd.add_argument("--content", required=True)
    create_cmd.add_argument("--category", default="Class Discussion")
    create_cmd.add_argument("--type", default="question", choices=["question", "post"])
    create_cmd.add_argument("--private", action="store_true")
    create_cmd.add_argument("--anonymous", action="store_true")

    edit_cmd = sub.add_parser("edit-thread", help="Edit an existing thread.")
    edit_cmd.add_argument("--thread-id", type=int, required=True)
    edit_cmd.add_argument("--title")
    edit_cmd.add_argument("--content")
    edit_cmd.add_argument("--category")
    edit_cmd.add_argument("--type", choices=["question", "post"])
    edit_cmd.add_argument("--private", action="store_true")
    edit_cmd.add_argument("--public", action="store_true")
    edit_cmd.add_argument("--anonymous", action="store_true")
    edit_cmd.add_argument("--named", action="store_true")

    delete_cmd = sub.add_parser("delete-thread", help="Delete a thread.")
    delete_cmd.add_argument("--thread-id", type=int, required=True)

    comment_cmd = sub.add_parser("add-comment", help="Add a top-level comment to a thread.")
    comment_cmd.add_argument("--thread-id", type=int, required=True)
    comment_cmd.add_argument("--content", required=True)
    comment_cmd.add_argument("--private", action="store_true")
    comment_cmd.add_argument("--anonymous", action="store_true")

    answer_cmd = sub.add_parser("add-answer", help="Add an answer to a question thread.")
    answer_cmd.add_argument("--thread-id", type=int, required=True)
    answer_cmd.add_argument("--content", required=True)
    answer_cmd.add_argument("--private", action="store_true")
    answer_cmd.add_argument("--anonymous", action="store_true")

    reply_cmd = sub.add_parser("reply-comment", help="Reply under an existing comment.")
    reply_cmd.add_argument("--comment-id", type=int, required=True)
    reply_cmd.add_argument("--content", required=True)
    reply_cmd.add_argument("--private", action="store_true")
    reply_cmd.add_argument("--anonymous", action="store_true")

    answer_thread_cmd = sub.add_parser("answer-thread", help="Answer a thread using an answer for questions or a comment for posts.")
    answer_thread_cmd.add_argument("--thread-id", type=int, required=True)
    answer_thread_cmd.add_argument("--content", required=True)
    answer_thread_cmd.add_argument("--private", action="store_true")
    answer_thread_cmd.add_argument("--anonymous", action="store_true")
    answer_thread_cmd.add_argument("--accept", action="store_true", help="Accept the created answer when the thread is a question.")

    edit_comment_cmd = sub.add_parser("edit-comment", help="Edit an existing comment, answer, or reply.")
    edit_comment_cmd.add_argument("--thread-id", type=int, required=True)
    edit_comment_cmd.add_argument("--comment-id", type=int, required=True)
    edit_comment_cmd.add_argument("--content", required=True)
    edit_comment_cmd.add_argument("--private", action="store_true")
    edit_comment_cmd.add_argument("--public", action="store_true")
    edit_comment_cmd.add_argument("--anonymous", action="store_true")
    edit_comment_cmd.add_argument("--named", action="store_true")

    delete_comment_cmd = sub.add_parser("delete-comment", help="Delete a comment, answer, or reply.")
    delete_comment_cmd.add_argument("--comment-id", type=int, required=True)
    delete_comment_cmd.add_argument("--thread-id", type=int)

    accept_cmd = sub.add_parser("accept-answer", help="Accept an answer comment.")
    accept_cmd.add_argument("--comment-id", type=int, required=True)

    unaccept_cmd = sub.add_parser("unaccept-answer", help="Unaccept an answer comment.")
    unaccept_cmd.add_argument("--comment-id", type=int, required=True)

    star_cmd = sub.add_parser("star", help="Star a thread.")
    star_cmd.add_argument("--thread-id", type=int, required=True)

    unstar_cmd = sub.add_parser("unstar", help="Unstar a thread.")
    unstar_cmd.add_argument("--thread-id", type=int, required=True)

    watch_cmd = sub.add_parser("watch", help="Set thread watch state.")
    watch_cmd.add_argument("--thread-id", type=int, required=True)
    watch_cmd.add_argument("--state", required=True, choices=["watching", "not-watching", "ignoring"])

    upvote_cmd = sub.add_parser("upvote", help="Vote on a thread.")
    upvote_cmd.add_argument("--thread-id", type=int, required=True)

    unvote_cmd = sub.add_parser("unvote", help="Remove a vote from a thread.")
    unvote_cmd.add_argument("--thread-id", type=int, required=True)

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    storage_state = Path(args.storage_state).expanduser()
    if not storage_state.exists():
        raise SystemExit(f"Saved Ed session not found: {storage_state}")
    token = load_token(storage_state)
    if not token:
        raise SystemExit("Could not load authToken:us from saved session.")

    client = EdClient(token)
    result: Any

    if args.command == "list-threads":
        keyword_re = re.compile(args.keyword, re.IGNORECASE) if args.keyword else None
        threads = client.list_threads(args.course_id, args.sort, args.page_size)
        summaries = []
        for thread in threads:
            if not matches_filters(thread, args.category, keyword_re):
                continue
            summaries.append(
                {
                    "id": thread.get("id"),
                    "title": thread.get("title"),
                    "category": thread.get("category"),
                    "type": thread.get("type"),
                    "reply_count": thread.get("reply_count"),
                    "is_private": thread.get("is_private"),
                    "url": f"https://edstem.org/us/courses/{args.course_id}/discussion/{thread.get('id')}",
                }
            )
        result = {
            "generatedAt": utc_now(),
            "courseId": args.course_id,
            "sort": args.sort,
            "count": len(summaries),
            "threads": summaries,
        }
    elif args.command == "export":
        keyword_re = re.compile(args.keyword, re.IGNORECASE) if args.keyword else None
        list_threads = client.list_threads(args.course_id, args.sort, args.page_size)
        details: list[dict[str, Any]] = []
        summaries: list[dict[str, Any]] = []
        for item in list_threads:
            thread_id = item.get("id")
            if not thread_id:
                continue
            detail_payload = client.get_thread(int(thread_id))
            thread = detail_payload.get("thread", {})
            if not isinstance(thread, dict):
                continue
            if not matches_filters(thread, args.category, keyword_re):
                continue
            details.append(detail_payload)
            summaries.append(summarize_thread(thread))
        json_path, md_path = write_export(
            Path(args.out_dir),
            args.course_id,
            args.sort,
            args.category,
            args.keyword,
            summaries,
            details,
        )
        result = {
            "generatedAt": utc_now(),
            "courseId": args.course_id,
            "threadCount": len(details),
            "json": str(json_path.resolve()),
            "md": str(md_path.resolve()),
        }
    elif args.command == "get-thread":
        result = client.get_thread(args.thread_id)
    elif args.command == "create-thread":
        result = client.create_thread(
            args.course_id,
            args.title,
            args.content,
            args.category,
            args.type,
            args.private,
            args.anonymous,
        )
    elif args.command == "edit-thread":
        is_private = True if args.private else (False if args.public else None)
        is_anonymous = True if args.anonymous else (False if args.named else None)
        result = client.edit_thread(
            args.thread_id,
            args.title,
            args.content,
            args.category,
            args.type,
            is_private,
            is_anonymous,
        )
    elif args.command == "delete-thread":
        result = client.delete_thread(args.thread_id)
    elif args.command == "add-comment":
        result = client.add_comment(args.thread_id, "comment", args.content, args.private, args.anonymous)
    elif args.command == "add-answer":
        result = client.add_comment(args.thread_id, "answer", args.content, args.private, args.anonymous)
    elif args.command == "answer-thread":
        thread = client.get_thread(args.thread_id).get("thread", {})
        if not isinstance(thread, dict):
            raise SystemExit(f"Thread {args.thread_id} could not be loaded.")
        mode = "answer" if thread.get("type") == "question" else "comment"
        result = client.add_comment(args.thread_id, mode, args.content, args.private, args.anonymous)
        if args.accept and mode == "answer":
            accepted = client.accept_answer(result["comment"]["id"])
            result = {
                "mode": mode,
                "created": result,
                "accepted": accepted,
            }
        else:
            result = {
                "mode": mode,
                "created": result,
            }
    elif args.command == "edit-comment":
        is_private = True if args.private else (False if args.public else None)
        is_anonymous = True if args.anonymous else (False if args.named else None)
        result = client.edit_comment(
            args.comment_id,
            args.thread_id,
            args.content,
            is_private,
            is_anonymous,
        )
    elif args.command == "delete-comment":
        result = client.delete_comment(args.comment_id, args.thread_id)
    elif args.command == "reply-comment":
        result = client.reply_comment(args.comment_id, args.content, args.private, args.anonymous)
    elif args.command == "accept-answer":
        result = client.accept_answer(args.comment_id)
    elif args.command == "unaccept-answer":
        result = client.unaccept_answer(args.comment_id)
    elif args.command == "star":
        result = client.star(args.thread_id, True)
    elif args.command == "unstar":
        result = client.star(args.thread_id, False)
    elif args.command == "watch":
        state_map = {"watching": True, "not-watching": None, "ignoring": False}
        result = client.watch(args.thread_id, state_map[args.state])
    elif args.command == "upvote":
        result = client.vote(args.thread_id, True)
    elif args.command == "unvote":
        result = client.vote(args.thread_id, False)
    else:
        raise SystemExit(f"Unknown command: {args.command}")

    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
