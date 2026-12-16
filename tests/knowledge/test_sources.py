import pytest

from aios.entities.knowledge.path_source import PathSource
from aios.entities.knowledge.upload_source import UploadSource
from aios.knowledge.glob_pattern import GlobPattern
from aios.knowledge.knowledge_file_error import KnowledgeFileError
from tests.fakes.open_audience import OpenAudience
from tests.fakes.world import World
from tests.knowledge.documents import Documents
from tests.knowledge.knowledge_world import KnowledgeWorld


def knowledge(tmp_path) -> KnowledgeWorld:
    w = World()
    return KnowledgeWorld(tmp_path, w.store, w.conversations, OpenAudience(), w.clock)


def test_a_folder_lists_the_files_it_can_read_with_their_links(tmp_path) -> None:
    k = knowledge(tmp_path)
    root = tmp_path / "mnt"
    (root / "QMS" / "Released").mkdir(parents=True)
    (root / "QMS" / "Released" / "SOP 1.pdf").write_bytes(Documents.pdf(["x"]))
    (root / "QMS" / "notes.md").write_text("x")
    (root / "QMS" / "image.png").write_bytes(b"\x89PNG")
    (root / ".hidden.md").write_text("x")
    source = PathSource(path=str(root), link_base="https://sp.example/sites/QMS/")
    listing = k.path_reader.list("sops", "path0/", source)
    assert sorted(f.name for f in listing.files) == ["QMS/Released/SOP 1.pdf", "QMS/notes.md"]
    pdf = next(f for f in listing.files if f.name.endswith(".pdf"))
    assert pdf.key == "path0/QMS/Released/SOP 1.pdf"
    assert pdf.link == "https://sp.example/sites/QMS/QMS/Released/SOP%201.pdf"


def test_include_patterns_choose_the_files(tmp_path) -> None:
    k = knowledge(tmp_path)
    root = tmp_path / "mnt"
    (root / "Released").mkdir(parents=True)
    (root / "Released" / "a.md").write_text("x")
    (root / "Draft.md").write_text("x")
    listing = k.path_reader.list(
        "sops", "p/", PathSource(path=str(root), include=["Released/**/*"])
    )
    assert [f.name for f in listing.files] == ["Released/a.md"]
    assert GlobPattern("**/*.pdf").matches("a.PDF")
    assert GlobPattern("**/*.pdf").matches("x/y/a.pdf")
    assert not GlobPattern("*.pdf").matches("x/a.pdf")


def test_the_data_dir_and_system_folders_are_never_a_source(tmp_path) -> None:
    k = knowledge(tmp_path)
    k.data.mkdir()
    assert "never reach" in (k.path_reader.problem(str(k.data)) or "")
    assert "never reach" in (k.path_reader.problem(str(k.data / "knowledge")) or "")
    assert k.path_reader.problem("/proc") is not None
    assert k.path_reader.problem("relative/path") is not None
    listing = k.path_reader.list("sops", "p/", PathSource(path=str(k.data)))
    assert listing.failed and not listing.files


def test_a_symbolic_link_out_of_the_folder_is_not_followed(tmp_path) -> None:
    k = knowledge(tmp_path)
    outside = tmp_path / "secret"
    outside.mkdir()
    (outside / "keys.md").write_text("the secret")
    root = tmp_path / "mnt"
    root.mkdir()
    (root / "ok.md").write_text("fine")
    (root / "leak.md").symlink_to(outside / "keys.md")
    (root / "folder").symlink_to(outside, target_is_directory=True)
    listing = k.path_reader.list("sops", "p/", PathSource(path=str(root)))
    assert [f.name for f in listing.files] == ["ok.md"]


def test_an_upload_must_be_a_readable_kind_under_a_plain_name(tmp_path) -> None:
    k = knowledge(tmp_path)
    k.upload("sops", "SOP Deviations.pdf", Documents.pdf(["x"]))
    assert [f.name for f in k.files.list("sops")] == ["SOP Deviations.pdf"]
    with pytest.raises(KnowledgeFileError, match="cannot read"):
        k.files.save("sops", "virus.exe", b"MZ")
    with pytest.raises(KnowledgeFileError, match="not what its name says"):
        k.files.save("sops", "fake.pdf", b"just text")
    for bad in ("../escape.md", "a/b.md", ".hidden.md", "", "x\n.md"):
        with pytest.raises(KnowledgeFileError):
            k.files.save("sops", bad, b"text")
    assert not (k.paths.folder("sops") / "escape.md").exists()


def test_the_same_name_again_replaces_the_upload(tmp_path) -> None:
    k = knowledge(tmp_path)
    k.upload("sops", "a.md", "one")
    k.upload("sops", "a.md", "two two")
    files = k.files.list("sops")
    assert [(f.name, f.size) for f in files] == [("a.md", 7)]


def test_upload_links_are_made_from_the_source_base(tmp_path) -> None:
    k = knowledge(tmp_path)
    k.upload("sops", "SOP 1.md", "x")
    reader = k.sources.reader("upload")
    assert reader is not None
    listing = reader.list("sops", "upload0/", UploadSource(link_base="https://sp.example/lib"))
    assert listing.files[0].link == "https://sp.example/lib/SOP%201.md"
    plain = reader.list("sops", "upload0/", UploadSource(link_base="javascript:alert(1)"))
    assert plain.files[0].link is None
