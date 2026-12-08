"""Read HTML as a tree while preserving nested text order."""
from html.parser import HTMLParser
from xml.etree.ElementTree import Element, SubElement

VOID = set("area base br col embed hr img input link meta param source track wbr".split())


class HtmlTree(HTMLParser):
    def __init__(self, body):
        super().__init__()
        self.root = Element("page")
        self.stack = [self.root]
        try:
            source = body.decode("utf-8-sig")
        except UnicodeDecodeError:
            source = body.decode("windows-1252", errors="replace")
        self.feed(source)
        self.close()

    def handle_starttag(self, tag, attrs):
        node = SubElement(self.stack[-1], tag, {key: val or "" for key, val in attrs})
        if tag not in VOID:
            self.stack.append(node)

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                return

    def handle_data(self, value):
        parent = self.stack[-1]
        if len(parent):
            child = parent[-1]
            child.tail = (child.tail or "") + value
        else:
            parent.text = (parent.text or "") + value


def element_text(node):
    return " ".join(" ".join(node.itertext()).split())


def elements_with_class(tree, name):
    return (node for node in tree.iter() if name in node.get("class", "").split())


