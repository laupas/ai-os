from dependency_injector import containers, providers

from aios.conversations.artifact_publisher import ArtifactPublisher
from aios.conversations.artifact_store import ArtifactStore
from aios.conversations.conversation_deleter import ConversationDeleter
from aios.conversations.conversation_files import ConversationFiles
from aios.conversations.conversation_lock_manager import ConversationLockManager
from aios.conversations.conversation_opener import ConversationOpener
from aios.conversations.conversation_resolver import ConversationResolver
from aios.conversations.document_keeper import DocumentKeeper
from aios.conversations.document_readers import DocumentReaders
from aios.conversations.image_normalizer import ImageNormalizer
from aios.conversations.image_store import ImageStore
from aios.conversations.message_recorder import MessageRecorder
from aios.conversations.turn_canceller import TurnCanceller


class ConversationsContainer(containers.DeclarativeContainer):
    """Conversation bookkeeping. The gateway is in `GatewayContainer`, because it
    needs the engine, which in turn needs the recorder from here."""

    conversations = providers.Dependency()
    append_log = providers.Dependency()
    clock = providers.Dependency()
    ids = providers.Dependency()
    observers = providers.Dependency(default=[])
    document_store = providers.Dependency()
    presenters = providers.Dependency()
    public_url = providers.Dependency(default=None)

    resolver = providers.Singleton(
        ConversationResolver, conversations=conversations, clock=clock, ids=ids
    )
    recorder = providers.Singleton(
        MessageRecorder, log=append_log, clock=clock, ids=ids, observers=observers
    )
    opener = providers.Singleton(ConversationOpener, resolver=resolver, recorder=recorder)
    artifacts = providers.Singleton(ArtifactStore, store=document_store)
    images = providers.Singleton(
        ImageStore, store=document_store, normalizer=providers.Singleton(ImageNormalizer), ids=ids
    )
    documents = providers.Singleton(
        DocumentKeeper,
        store=artifacts,
        recorder=recorder,
        clock=clock,
        ids=ids,
        readers=providers.Singleton(DocumentReaders.standard),
    )
    files = providers.Singleton(ConversationFiles, artifacts=artifacts, images=images)
    publisher = providers.Singleton(
        ArtifactPublisher,
        store=artifacts,
        recorder=recorder,
        conversations=conversations,
        presenters=presenters,
        clock=clock,
        ids=ids,
        public_url=public_url,
    )
    locks = providers.Singleton(ConversationLockManager)
    canceller = providers.Singleton(TurnCanceller)
    deleter = providers.Singleton(
        ConversationDeleter,
        conversations=conversations,
        recorder=recorder,
        canceller=canceller,
        artifacts=artifacts,
        images=images,
    )
