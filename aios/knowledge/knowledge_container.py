from dependency_injector import containers, providers

from aios.approvals.file_root_guard import FileRootGuard
from aios.engine.claude_credentials import ClaudeCredentials
from aios.knowledge.azure_openai_embedder import AzureOpenAiEmbedder
from aios.knowledge.chunker import Chunker
from aios.knowledge.claude_reranker import ClaudeReranker
from aios.knowledge.docx_extractor import DocxExtractor
from aios.knowledge.embedding_models import EmbeddingModels
from aios.knowledge.extractor_registry import ExtractorRegistry
from aios.knowledge.knowledge_access import KnowledgeAccess
from aios.knowledge.knowledge_data_remover import KnowledgeDataRemover
from aios.knowledge.knowledge_files import KnowledgeFiles
from aios.knowledge.knowledge_indexer import KnowledgeIndexer
from aios.knowledge.knowledge_paths import KnowledgePaths
from aios.knowledge.knowledge_reindex_job import KnowledgeReindexJob
from aios.knowledge.knowledge_search import KnowledgeSearch
from aios.knowledge.knowledge_settings import KnowledgeSettings
from aios.knowledge.knowledge_sources import KnowledgeSources
from aios.knowledge.knowledge_status_file import KnowledgeStatusFile
from aios.knowledge.local_embedder import LocalEmbedder
from aios.knowledge.markdown_extractor import MarkdownExtractor
from aios.knowledge.openai_embedder import OpenAiEmbedder
from aios.knowledge.path_source_reader import PathSourceReader
from aios.knowledge.pdf_extractor import PdfExtractor
from aios.knowledge.plain_text_extractor import PlainTextExtractor
from aios.knowledge.selected_embedder import SelectedEmbedder
from aios.knowledge.upload_source_reader import UploadSourceReader
from aios.knowledge.voyage_embedder import VoyageEmbedder


class KnowledgeContainer(containers.DeclarativeContainer):
    """Knowledge collections: their sources, index, search and who may use them.
    A new kind of document is a `TextExtractor` in `extractors`; a new kind of
    source a `SourceReader` in `sources`; a new embedding service an `Embedder` in
    `embedder`."""

    collections = providers.Dependency()
    embeds = providers.Dependency()
    conversations = providers.Dependency()
    audience = providers.Dependency()
    resolver = providers.Dependency()
    data_dir = providers.Dependency()
    protected_dirs = providers.Dependency()  # never a source, like the file roots
    clock = providers.Dependency()
    config = providers.Dependency()  # a getter: `knowledge` in aios.yaml now
    timezone = providers.Dependency()  # a getter: `timezone` in aios.yaml now
    agent_config = providers.Dependency()  # a getter: `agent` in aios.yaml, for the sign-in
    repo_dir = providers.Dependency()

    max_bytes = providers.Callable(lambda c: lambda: c().max_file_mb * 1024**2, config)
    paths = providers.Singleton(
        KnowledgePaths, root=providers.Callable(lambda d: d / "knowledge", data_dir)
    )
    settings = providers.Singleton(KnowledgeSettings, resolver=resolver)
    models = providers.Singleton(
        EmbeddingModels,
        directory=providers.Callable(lambda d: d / "models" / "knowledge", data_dir),
    )
    local = providers.Singleton(LocalEmbedder, settings=settings, models=models)
    embedder = providers.Singleton(
        SelectedEmbedder,
        settings=settings,
        local=local,
        openai=providers.Singleton(OpenAiEmbedder, settings=settings),
        azure=providers.Singleton(AzureOpenAiEmbedder, settings=settings),
        voyage=providers.Singleton(VoyageEmbedder, settings=settings),
    )
    reranker = providers.Singleton(
        ClaudeReranker,
        settings=settings,
        credentials=providers.Singleton(
            ClaudeCredentials,
            auth=providers.Callable(lambda c: lambda: c().auth, agent_config),
            resolver=resolver,
        ),
        repo_dir=repo_dir,
    )
    extractors = providers.Singleton(
        ExtractorRegistry,
        extractors=providers.List(
            providers.Singleton(PdfExtractor),
            providers.Singleton(DocxExtractor),
            providers.Singleton(MarkdownExtractor),
            providers.Singleton(PlainTextExtractor),
        ),
    )
    path_reader = providers.Singleton(
        PathSourceReader,
        guard=providers.Singleton(FileRootGuard, protected=protected_dirs),
        extractors=extractors,
        max_bytes=max_bytes,
    )
    sources = providers.Singleton(
        KnowledgeSources,
        readers=providers.List(providers.Singleton(UploadSourceReader, paths=paths), path_reader),
    )
    files = providers.Singleton(KnowledgeFiles, paths=paths, extractors=extractors)
    status = providers.Singleton(KnowledgeStatusFile, paths=paths)
    search = providers.Singleton(KnowledgeSearch, paths=paths, embedder=embedder, reranker=reranker)
    remover = providers.Singleton(KnowledgeDataRemover, paths=paths, search=search)
    access = providers.Singleton(
        KnowledgeAccess,
        collections=collections,
        embeds=embeds,
        conversations=conversations,
        audience=audience,
    )
    indexer = providers.Singleton(
        KnowledgeIndexer,
        paths=paths,
        sources=sources,
        extractors=extractors,
        chunker=providers.Singleton(Chunker),
        embedder=embedder,
        status=status,
        clock=clock,
        max_bytes=max_bytes,
    )
    job = providers.Singleton(
        KnowledgeReindexJob,
        collections=collections,
        indexer=indexer,
        status=status,
        embedder=embedder,
        clock=clock,
        config=config,
        timezone=timezone,
        remover=remover,
    )
