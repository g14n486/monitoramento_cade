"""Parse HTML into an ElementTree while preserving nested text order."""

import re
from collections.abc import Iterator
from html.parser import HTMLParser
from xml.etree.ElementTree import Element, SubElement

from document_text.text_decoding import LATIN1_FAMILY, decode_portal_bytes

VOID_TAGS = frozenset("area base br col embed hr img input link meta param source track wbr".split())
COMMENT_ID_ATTRIBUTE = "data-comment-id"
_NUMERIC_COMMENT = re.compile(r"\s*(\d+)\s*")


class HtmlTree(HTMLParser):
    """Tolerant HTML parser building an ElementTree from raw bytes.

    A numeric HTML comment (``<!-- 123 -->``) is exposed as the
    ``data-comment-id`` attribute of the next element; SEI uses these comments
    as stable identifiers of movement rows.
    """

    def __init__(self, body: bytes, charset: str = "") -> None:
        super().__init__()
        self.root = Element("page")
        self.stack = [self.root]
        self._pending_comment_id = ""
        self.feed(decode_html(body, charset))
        self.close()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = {key: value or "" for key, value in attrs}
        if self._pending_comment_id:
            attributes[COMMENT_ID_ATTRIBUTE] = self._pending_comment_id
            self._pending_comment_id = ""
        node = SubElement(self.stack[-1], tag, attributes)
        if tag not in VOID_TAGS:
            self.stack.append(node)

    def handle_endtag(self, tag: str) -> None:
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                return

    def handle_data(self, value: str) -> None:
        parent = self.stack[-1]
        if len(parent):
            child = parent[-1]
            child.tail = (child.tail or "") + value
        else:
            parent.text = (parent.text or "") + value

    def handle_comment(self, data: str) -> None:
        match = _NUMERIC_COMMENT.fullmatch(data)
        self._pending_comment_id = match[1] if match else ""


def decode_html(body: bytes, charset: str = "") -> str:
    """Decode a portal page: latin-1 family (declared or not UTF-8) with UTF-8 islands, else the declared charset."""
    declared = charset.lower()
    if declared in LATIN1_FAMILY:
        return decode_portal_bytes(body)
    if declared:
        try:
            return body.decode(declared, errors="replace")
        except LookupError:
            pass
    try:
        return body.decode("utf-8-sig")
    except UnicodeDecodeError:
        return decode_portal_bytes(body)


def element_text(node: Element) -> str:
    """Return normalized whitespace-collapsed text inside an element."""
    return " ".join(" ".join(node.itertext()).split())


def elements_with_class(tree: Element, class_name: str) -> Iterator[Element]:
    """Yield elements whose CSS class list contains class_name."""
    return (node for node in tree.iter() if class_name in node.get("class", "").split())
