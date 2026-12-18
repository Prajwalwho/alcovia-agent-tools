import re

from app.args import parse_args
from app.errors import ToolError
from app.tools.base import Tool

MAX_QUERY_LEN = 300
MIN_COVERAGE = 0.6  # share of the query's meaningful words an entry must match
MAX_RESULTS = 5

STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "do", "does", "did",
    "i", "me", "my", "we", "our", "you", "your", "it", "its", "how", "what", "when",
    "where", "which", "who", "why", "can", "could", "should", "would", "will", "to",
    "of", "in", "on", "at", "for", "and", "or", "if", "there", "any", "about", "with",
    "from", "by", "this", "that", "get", "have", "has", "much", "many", "please",
    "help", "tell", "know", "want", "need", "like", "also", "so", "as", "per",
    "next", "last", "upcoming", "today", "tomorrow", "yesterday", "current", "latest", "now",
}
# stem -> stem, so "move" / "postpone" find "reschedule", etc.
SYNONYMS = {"mov": "reschedul", "postpon": "reschedul", "switch": "chang",
            "holiday": "break", "vacation": "break"}


def _stem(word: str) -> str:
    for suffix in ("ing", "ed", "es", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            word = word[: -len(suffix)]
            break
    if word.endswith("e") and len(word) > 3:
        word = word[:-1]
    return SYNONYMS.get(word, word)


def _tokens(text: str) -> set[str]:
    return {_stem(w) for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOPWORDS}


def _question_key(question: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", question.lower()))


def _visible_to(faq: dict, caller) -> bool:
    return faq["audience"] == "all" or (faq["audience"] == "internal" and caller.role == "coach")


def search_faqs(store, caller, args):
    a = parse_args(args, required=("query",))
    query = a["query"]
    if len(query) > MAX_QUERY_LEN:
        raise ToolError("invalid_request", f"'query' must be at most {MAX_QUERY_LEN} characters.")
    wanted = _tokens(query)
    if not wanted:
        raise ToolError(
            "needs_clarification",
            "The query is too vague to search. Ask the user what they want to know, "
            "e.g. 'refund policy' or 'how to reschedule a session'.",
        )

    # 1) audience filter  2) when two entries ask the same question, keep the newest
    newest: dict[str, dict] = {}
    for faq in store.faqs:
        if not _visible_to(faq, caller):
            continue
        key = _question_key(faq["question"])
        if key not in newest or faq["updated_at"] > newest[key]["updated_at"]:
            newest[key] = faq

    scored = []
    for faq in newest.values():
        in_question = wanted & _tokens(faq["question"])
        in_answer = (wanted & _tokens(faq["answer"])) - in_question
        if not in_question:
            continue  # an answer-only match is too weak to present as relevant
        if (len(in_question) + len(in_answer)) / len(wanted) < MIN_COVERAGE:
            continue
        score = 3 * len(in_question) + len(in_answer)
        scored.append((-score, _inverted(faq["updated_at"]), faq["faq_id"], faq))
    scored.sort(key=lambda r: r[:3])

    return {
        "results": [
            {"faq_id": f["faq_id"], "question": f["question"],
             "answer": f["answer"], "updated_at": f["updated_at"]}
            for *_, f in scored[:MAX_RESULTS]
        ]
    }


def _inverted(iso_date: str) -> int:
    return -int(iso_date.replace("-", ""))  # newer date sorts first


TOOLS = [
    Tool(
        name="search_faqs",
        description=(
            "Search the Alcovia programme FAQ for general policy questions: reschedule rules, "
            "refunds, payments, session length, workshops, winter break, pausing, changing a "
            "mentor, how to contact a coach. Pass the user's question or a few keywords. "
            "Results are best-first. Each has an 'updated_at'; superseded older answers are "
            "already removed. An EMPTY list means the FAQ has no answer: say you do not know "
            "and offer escalate_to_coach, never answer from your own guess. Do NOT use this for "
            "a specific student's data (their sessions, roadmap or progress): use "
            "list_sessions, get_roadmap or get_progress. Returns needs_clarification if the "
            "query has no meaningful words: ask the user what they want to know."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "The question or keywords, e.g. 'refund policy'. Max 300 characters.",
                }
            },
            "required": ["query"],
            "additionalProperties": False,
        },
        handler=search_faqs,
    )
]