from dataclasses import dataclass
from pathlib import Path


@dataclass
class QueryItem:
    id: str
    text: str | None
    read_error: str | None = None


def read_inbox(inbox_dir: str | Path) -> list[QueryItem]:
    """Lista los archivos .txt de inbox/ en orden, extrae el id y lee el contenido en UTF-8."""
    folder = Path(inbox_dir)
    if not folder.exists() or not folder.is_dir():
        return []

    items: list[QueryItem] = []

    for file_path in sorted(folder.glob("*.txt")):
        query_id = file_path.stem
        try:
            content = file_path.read_text(encoding="utf-8")
            items.append(QueryItem(id=query_id, text=content, read_error=None))
        except UnicodeDecodeError:
            items.append(
                QueryItem(
                    id=query_id,
                    text=None,
                    read_error="El archivo no tiene una codificación UTF-8 válida.",
                )
            )
        except OSError as exc:
            items.append(
                QueryItem(
                    id=query_id,
                    text=None,
                    read_error=f"No se pudo leer el archivo: {exc}",
                )
            )

    return items