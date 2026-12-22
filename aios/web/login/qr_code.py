import base64
import io

import segno


class QrCode:
    """A QR code as a picture the console can show (`img-src data:`)."""

    @staticmethod
    def data_uri(text: str) -> str:
        out = io.BytesIO()
        segno.make(text, error="m").save(out, kind="svg", scale=5, border=2)
        return "data:image/svg+xml;base64," + base64.b64encode(out.getvalue()).decode()
