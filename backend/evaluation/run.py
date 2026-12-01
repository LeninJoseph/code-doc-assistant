"""Scores the assistant's answers with Ragas.

Run from backend/, after indexing the repository named in the question file:

    uv run --group eval python -m evaluation.run

Every run calls OpenAI, which is billed to your API key.
"""

import argparse
import asyncio
import json
import os
from datetime import datetime
from pathlib import Path
from statistics import mean

from langchain_core.documents import Document
from langchain_openai import ChatOpenAI, OpenAIEmbeddings

from bootstrap import build_services
from config import load_settings
from db.chat_history import InMemoryChatHistory
from db.vector_store import ChromaVectorStore
from domain.errors import RepoNotReady
from domain.repo_url import get_repo_id
from services.chat_service import ChatService, format_context
from services.ports import VectorStore

EVAL_DIR = Path(__file__).resolve().parent


class RecordingVectorStore:
    """Passes searches to a real store and remembers what they returned."""

    def __init__(self, store: VectorStore):
        self._store = store
        self.retrieved: list[Document] = []

    def search(self, repo_id: str, query: str, limit: int) -> list[Document]:
        documents = self._store.search(repo_id, query, limit)
        self.retrieved += documents
        return documents


def unique_contexts(documents: list[Document]) -> list[str]:
    """Format each excerpt as the model saw it, dropping repeats."""
    return list(dict.fromkeys(format_context([doc]) for doc in documents))


def file_metrics(documents: list[Document], expected: list[str]) -> dict[str, float]:
    """Check whether, and how early, one of the expected files was retrieved."""
    files = list(dict.fromkeys(doc.metadata["source"] for doc in documents))
    rank = next((i for i, f in enumerate(files, 1) if f in expected), None)
    return {
        "file_hit": 1.0 if rank else 0.0,
        "reciprocal_rank": 1 / rank if rank else 0.0,
    }


def build_scorers(judge_model: str, embedding_model: str, api_key: str) -> dict:
    # Ragas sends usage analytics unless told not to
    os.environ.setdefault("RAGAS_DO_NOT_TRACK", "true")
    from openai import AsyncOpenAI
    from ragas.embeddings.base import embedding_factory
    from ragas.llms import llm_factory
    from ragas.metrics.collections import (AnswerRelevancy, ContextPrecision,
                                           ContextRecall, Faithfulness)

    client = AsyncOpenAI(api_key=api_key)
    # The default limit is too small to list the claims in a long answer
    llm = llm_factory(judge_model, client=client, max_tokens=4096)
    embeddings = embedding_factory(
        "openai", model=embedding_model, client=client, interface="modern")
    return {
        "faithfulness": Faithfulness(llm=llm),
        "answer_relevancy": AnswerRelevancy(llm=llm, embeddings=embeddings),
        "context_precision": ContextPrecision(llm=llm),
        "context_recall": ContextRecall(llm=llm),
    }


def metric_inputs(item: dict, answer: str, contexts: list[str]) -> dict[str, dict]:
    """Choose the metrics that apply to a question, with the arguments for each."""
    question = item["question"]
    inputs = {}
    if contexts:
        inputs["faithfulness"] = {
            "user_input": question, "response": answer,
            "retrieved_contexts": contexts}
    # A correct "I can't tell" answer would be scored as irrelevant
    if item.get("answerable", True):
        inputs["answer_relevancy"] = {"user_input": question, "response": answer}
    if contexts and "reference" in item:
        for name in ("context_precision", "context_recall"):
            inputs[name] = {
                "user_input": question, "reference": item["reference"],
                "retrieved_contexts": contexts}
    return inputs


async def score(scorers: dict, inputs: dict[str, dict]) -> tuple[dict, dict]:
    """Run each metric. One failure doesn't stop the rest."""
    scores, errors = {}, {}
    for name, arguments in inputs.items():
        try:
            result = await scorers[name].ascore(**arguments)
            scores[name] = float(result.value)
        except Exception as error:
            errors[name] = str(error)
    return scores, errors


def averages(results: list[dict]) -> dict[str, float]:
    """Average each metric over the questions it was scored on."""
    names = dict.fromkeys(name for result in results for name in result["scores"])
    return {
        name: mean(r["scores"][name] for r in results if name in r["scores"])
        for name in names
    }


async def evaluate(chat: ChatService, store: RecordingVectorStore, scorers: dict,
                   repo_id: str, questions: list[dict]) -> list[dict]:
    results = []
    for number, item in enumerate(questions, 1):
        print(f"[{number}/{len(questions)}] {item['question']}", flush=True)
        store.retrieved = []
        # No session ID, so each question is asked without earlier history
        answer = chat.ask(repo_id, item["question"])
        contexts = unique_contexts(store.retrieved)

        scores, errors = await score(
            scorers, metric_inputs(item, answer, contexts))
        if "expected_files" in item:
            scores |= file_metrics(store.retrieved, item["expected_files"])
        for name, message in errors.items():
            print(f"    {name} failed: {message}")

        results.append({
            "question": item["question"], "answer": answer,
            "contexts": contexts, "scores": scores, "errors": errors})
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--questions", type=Path,
                        default=EVAL_DIR / "questions.json")
    parser.add_argument("--judge-model", default="gpt-4o-mini",
                        help="model that scores the answers")
    parser.add_argument("--limit", type=int, help="only run the first N questions")
    args = parser.parse_args()

    dataset = json.loads(args.questions.read_text(encoding="utf-8"))
    questions = dataset["questions"][:args.limit]
    repo_id = get_repo_id(dataset["repo_url"])

    settings = load_settings()
    services = build_services(settings)
    try:
        services.repos.require_ready(repo_id)
    except RepoNotReady:
        raise SystemExit(f"Index {dataset['repo_url']} in the app first.")

    store = RecordingVectorStore(ChromaVectorStore(
        settings.CHROMA_DIR,
        OpenAIEmbeddings(model=settings.EMBEDDING_MODEL_NAME,
                         api_key=settings.OPENAI_API_KEY)))
    chat = ChatService(
        services.repos, store,
        InMemoryChatHistory(settings.MAX_CHAT_TURNS, settings.MAX_CHATS),
        ChatOpenAI(model=settings.CHAT_MODEL_NAME, temperature=0,
                   api_key=settings.OPENAI_API_KEY))
    scorers = build_scorers(
        args.judge_model, settings.EMBEDDING_MODEL_NAME,
        settings.OPENAI_API_KEY.get_secret_value())

    results = asyncio.run(
        evaluate(chat, store, scorers, repo_id, questions))
    summary = averages(results)

    record = services.repos.get(repo_id)
    report = {
        # What was measured, so runs can be compared
        "repo_url": dataset["repo_url"],
        "commit": (record.details or {}).get("commit"),
        "chat_model": settings.CHAT_MODEL_NAME,
        "embedding_model": settings.EMBEDDING_MODEL_NAME,
        "judge_model": args.judge_model,
        "summary": summary,
        "results": results,
    }
    output = EVAL_DIR / "results" / f"{datetime.now():%Y%m%d-%H%M%S}.json"
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print()
    for name, value in summary.items():
        scored = sum(name in r["scores"] for r in results)
        print(f"{name:20} {value:.2f}  ({scored} questions)")
    print(f"\nDetails: {output}")


if __name__ == "__main__":
    main()
