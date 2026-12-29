"""Asks a language model to put a driver's story into the words of a recall notice."""

import time

PROMPT = """You help to find vehicle recalls. Below is a complaint from a driver.
Write the one sentence that a recall notice would use for the most likely defect. Name the part, \
how it fails, and what can happen. Do not name the vehicle. Do not add facts that the complaint \
does not support. Answer with the sentence only.

Complaint: {question}"""


def rewrite(chat, questions: list[str], pause: float = 1.2) -> list[str]:
    """`chat` takes a prompt and returns the answer."""
    rewritten = []
    for text in questions:
        begin = time.monotonic()
        rewritten.append(chat(PROMPT.format(question=text)).strip() or text)
        # The free workspace allows one question per second. After a refusal, the client waits much
        # longer than that, so it is faster never to be refused.
        time.sleep(max(0, pause - (time.monotonic() - begin)))
    return rewritten


def databricks_chat(model: str):
    from databricks.sdk import WorkspaceClient
    from databricks.sdk.service.serving import ChatMessage, ChatMessageRole

    serving = WorkspaceClient().serving_endpoints

    def chat(prompt: str) -> str:
        messages = [ChatMessage(role=ChatMessageRole.USER, content=prompt)]
        answer = serving.query(model, messages=messages, max_tokens=120, temperature=0)
        return answer.choices[0].message.content

    return chat
