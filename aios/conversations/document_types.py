from aios.entities.artifacts.artifact_format import ArtifactFormat

MIME_TYPES = tuple(f.mime_type for f in ArtifactFormat if f.is_document) + (
    "application/json",
    "application/xml",
    "application/yaml",
    "application/x-yaml",
    "application/toml",
    "application/javascript",
    "application/typescript",
    "application/sql",
    "application/x-sh",
    "application/x-python",
    "application/x-httpd-php",
    "application/graphql",
)
SUFFIXES = (".pdf", ".xlsx", ".docx", ".pptx", ".csv")
TEXT_SUFFIXES = (
    *(".txt", ".md", ".markdown", ".rst", ".log", ".json", ".jsonl", ".ndjson"),
    *(".yaml", ".yml", ".toml", ".ini", ".cfg", ".conf", ".env", ".properties"),
    *(".xml", ".html", ".htm", ".css", ".scss", ".svg", ".sql", ".graphql", ".tex"),
    *(".py", ".ipynb", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".vue", ".svelte"),
    *(".java", ".kt", ".kts", ".scala", ".groovy", ".gradle", ".c", ".h", ".cc", ".cpp"),
    *(".hpp", ".cs", ".fs", ".vb", ".go", ".rs", ".swift", ".m", ".rb", ".php", ".pl"),
    *(".lua", ".r", ".dart", ".ex", ".exs", ".erl", ".hs", ".clj", ".sh", ".bash"),
    *(".zsh", ".fish", ".ps1", ".bat", ".cmd", ".tf", ".hcl", ".bicep", ".nix"),
    *(".dockerfile", ".gitignore", ".editorconfig", ".diff", ".patch", ".srt", ".vtt"),
)
TEXT_NAMES = ("dockerfile", "makefile", "readme", "license", "procfile", "jenkinsfile")


class DocumentTypes:
    """Which files a channel takes as documents for the agent: PDFs, Excel, Word and
    PowerPoint files, CSV files and text of any kind (code, YAML, JSON, notes), by
    the type or name they claim. A first sieve only: `DocumentKeeper` looks at the
    bytes and keeps only what really is one."""

    @staticmethod
    def wanted(mime_type: str, name: str) -> bool:
        mime = mime_type.lower().split(";")[0].strip()
        lower = name.lower()
        return (
            mime in MIME_TYPES
            or mime.startswith("text/")
            or lower.endswith(SUFFIXES + TEXT_SUFFIXES)
            or lower.rsplit("/", 1)[-1] in TEXT_NAMES
        )
