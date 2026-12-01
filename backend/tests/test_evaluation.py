from langchain_core.documents import Document

from evaluation.run import averages, file_metrics, metric_inputs, unique_contexts


def doc(source, text="code"):
    return Document(page_content=text, metadata={"source": source})


def test_contexts_are_labelled_and_not_repeated():
    contexts = unique_contexts([doc("a.py"), doc("a.py"), doc("b.py")])

    assert contexts == ["File: a.py\ncode", "File: b.py\ncode"]


def test_file_metrics_rank_files_rather_than_chunks():
    retrieved = [doc("a.py", "1"), doc("a.py", "2"), doc("b.py")]

    assert file_metrics(retrieved, ["b.py"]) == {
        "file_hit": 1.0, "reciprocal_rank": 0.5}
    assert file_metrics(retrieved, ["c.py"]) == {
        "file_hit": 0.0, "reciprocal_rank": 0.0}


def test_metrics_depend_on_what_the_question_provides():
    full = metric_inputs({"question": "q", "reference": "r"}, "a", ["c"])
    unanswerable = metric_inputs(
        {"question": "q", "answerable": False}, "a", ["c"])
    no_search = metric_inputs({"question": "q", "reference": "r"}, "a", [])

    assert set(full) == {"faithfulness", "answer_relevancy",
                         "context_precision", "context_recall"}
    assert set(unanswerable) == {"faithfulness"}
    assert set(no_search) == {"answer_relevancy"}


def test_averages_skip_questions_without_a_score():
    results = [{"scores": {"faithfulness": 1.0}},
               {"scores": {"faithfulness": 0.5, "file_hit": 1.0}}]

    assert averages(results) == {"faithfulness": 0.75, "file_hit": 1.0}
