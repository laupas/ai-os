from aios.entities.knowledge.path_source import PathSource
from aios.entities.knowledge.storage_source import StorageSource
from aios.knowledge.glob_pattern import GlobPattern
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


async def test_a_storage_source_lists_what_the_storage_holds_and_links_into_the_console(
    tmp_path,
) -> None:
    k = knowledge(tmp_path)
    await k.collection()
    k.upload("sops", "SOP 1.md", "x")
    k.upload("sops", "Released/SOP 2.pdf", Documents.pdf(["x"]))
    k.upload("sops", "image.png", b"\x89PNG")
    (k.storages.paths.folder("sops") / ".aios").mkdir(parents=True, exist_ok=True)
    listing = k.storage_reader.list("sops", "storage0/", StorageSource(storage="sops"))
    assert sorted(f.name for f in listing.files) == ["Released/SOP 2.pdf", "SOP 1.md"]
    first = next(f for f in listing.files if f.name == "SOP 1.md")
    assert first.key == "storage0/SOP 1.md"
    assert first.link == "https://aios.example/#/storage/sops?path=SOP%201.md"


async def test_a_storage_source_can_take_one_folder_and_a_link_base(tmp_path) -> None:
    k = knowledge(tmp_path)
    await k.collection()
    k.upload("sops", "Released/SOP 2.md", "x")
    k.upload("sops", "Draft/SOP 3.md", "x")
    source = StorageSource(storage="sops", folder="Released", link_base="https://sp.example/lib")
    listing = k.storage_reader.list("sops", "storage0/", source)
    assert [(f.name, f.link) for f in listing.files] == [
        ("SOP 2.md", "https://sp.example/lib/SOP%202.md")
    ]
    plain = StorageSource(storage="sops", folder="Released", link_base="javascript:alert(1)")
    assert k.storage_reader.list("sops", "s/", plain).files[0].link is None
    console = k.storage_reader.list("sops", "s/", StorageSource(storage="sops", folder="Released"))
    assert console.files[0].link == "https://aios.example/#/storage/sops?path=Released/SOP%202.md"


def test_a_storage_source_never_leaves_the_storage(tmp_path) -> None:
    k = knowledge(tmp_path)
    escape = k.storage_reader.list("sops", "s/", StorageSource(storage="sops", folder="../../.."))
    assert escape.failed and not escape.files


async def test_a_synced_file_links_to_its_master(tmp_path) -> None:
    from aios.storages.storage_author import StorageAuthor

    k = knowledge(tmp_path)
    await k.collection()
    master = "https://contoso.sharepoint.com/sites/QMS/SOP%201.pdf"
    await k.storages.files.write(
        "sops", "SOP 1.md", b"x", StorageAuthor(synced_from="sharepoint", source_url=master)
    )
    listing = k.storage_reader.list("sops", "storage0/", StorageSource(storage="sops"))
    assert listing.files[0].link == master
