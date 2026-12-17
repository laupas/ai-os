from dependency_injector import containers, providers

from aios.approvals.file_root_guard import FileRootGuard
from aios.engine.claude_credentials import ClaudeCredentials
from aios.knowledge.azure_openai_embedder import AzureOpenAiEmbedder
from aios.knowledge.chunker import Chunker
from aios.knowledge.claude_reranker import ClaudeReranker
from aios.knowledge.embedding_models import EmbeddingModels
from aios.knowledge.folder_walk import FolderWalk
from aios.knowledge.knowledge_access import KnowledgeAccess
from aios.knowledge.knowledge_data_remover import KnowledgeDataRemover
from aios.knowledge.knowledge_indexer import KnowledgeIndexer
from aios.knowledge.knowledge_paths import KnowledgePaths
from aios.knowledge.knowledge_reindex_job import KnowledgeReindexJob
from aios.knowledge.knowledge_search import KnowledgeSearch
from aios.knowledge.knowledge_settings import KnowledgeSettings
from aios.knowledge.knowledge_sources import KnowledgeSources
from aios.knowledge.knowledge_status_file import KnowledgeStatusFile
from aios.knowledge.local_embedder import LocalEmbedder
from aios.knowledge.openai_embedder import OpenAiEmbedder
from aios.knowledge.path_source_reader import PathSourceReader
from aios.knowledge.selected_embedder import SelectedEmbedder
from aios.knowledge.storage_source_reader import StorageSourceReader
from aios.knowledge.voyage_embedder import VoyageEmbedder


class KnowledgeContainer(containers.DeclarativeContainer):
    """Knowledge collections: their sources, index, search and who may use them.
    A new kind of document is a `TextExtractor` in the storages' `extractors`; a new kind of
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
    storages = providers.Dependency(default=None)  # the storage collection, for who may search
    storage_paths = providers.Dependency()
    storage_links = providers.Dependency()
    extractors = providers.Dependency()  # `ExtractorRegistry`, shared with the storages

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
    walk = providers.Singleton(FolderWalk, extractors=extractors, max_bytes=max_bytes)
    path_reader = providers.Singleton(
        PathSourceReader,
        guard=providers.Singleton(FileRootGuard, protected=protected_dirs),
        walk=walk,
    )
    sources = providers.Singleton(
        KnowledgeSources,
        readers=providers.List(
            providers.Singleton(
                StorageSourceReader, paths=storage_paths, walk=walk, links=storage_links
            ),
            path_reader,
        ),
    )
    status = providers.Singleton(KnowledgeStatusFile, paths=paths)
    search = providers.Singleton(KnowledgeSearch, paths=paths, embedder=embedder, reranker=reranker)
    remover = providers.Singleton(KnowledgeDataRemover, paths=paths, search=search)
    access = providers.Singleton(
        KnowledgeAccess,
        collections=collections,
        embeds=embeds,
        conversations=conversations,
        audience=audience,
        storages=storages,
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
