from aios.progress.progress_labeler import ProgressLabeler


def test_names_the_subagent():
    label = ProgressLabeler().label("Agent", {"subagent_type": "second-brain"})
    assert label == "Asking the second-brain agent"


def test_unnamed_subagent_reads_naturally():
    assert ProgressLabeler().label("Agent", {}) == "Asking a helper agent"
