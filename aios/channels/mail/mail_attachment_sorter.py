from aios.channels.mail.mail_attachment import MailAttachment
from aios.channels.mail.sorted_attachments import SortedAttachments
from aios.conversations.document_types import DocumentTypes
from aios.conversations.inbound_file import InboundFile
from aios.conversations.inbound_image import InboundImage


class MailAttachmentSorter:
    """Which of a mail's attachments the agent gets: pictures (checked again by
    `ImageStore`), documents: PDFs, Office and text files (checked again by `DocumentKeeper`), up
    to `limit` in
    all. The rest is only named, never opened."""

    @staticmethod
    def sort(attachments: list[MailAttachment], limit: int) -> SortedAttachments:
        result = SortedAttachments()
        for attachment in attachments:
            kind = attachment.mime_type.lower()
            taken = len(result.images) + len(result.files)
            if taken >= limit:
                result.unopened.append(attachment.name)
            elif kind.startswith("image/"):
                result.images.append(InboundImage(data=attachment.data, name=attachment.name))
            elif DocumentTypes.wanted(kind, attachment.name):
                result.files.append(
                    InboundFile(data=attachment.data, name=attachment.name, mime_type=kind)
                )
            else:
                result.unopened.append(attachment.name)
        return result
