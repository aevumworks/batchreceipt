import hashlib
import unittest
from examples.opml_subscription_receipt import review
from xml.etree import ElementTree as ET


def opml(body, prefix="frss"):
    return (f'<opml version="2.0" xmlns:{prefix}="https://freshrss.org/opml"><body>{body}</body></opml>').encode()


def feed(label="Example", attrs="", url="https://example.invalid/feed"):
    return f'<outline text="{label}" type="rss" xmlUrl="{url}" {attrs}/>'


def folder(label, body):
    return f'<outline text="{label}">{body}</outline>'


def compare(a, b):
    return review(a, b, hashlib.sha256(a).hexdigest())


class TestReceipt(unittest.TestCase):
    def test_namespace_prefix_is_not_identity(self):
        a = opml(feed(attrs='frss:ttl="-60" frss:priority="hidden"'))
        b = opml(feed(attrs='alt:ttl="-60" alt:priority="hidden"'), "alt")
        self.assertEqual(compare(a,b)["status"], "match")

    def test_missing_sign_default_and_priority(self):
        for a,b,field in [('frss:ttl="-60"','frss:ttl="60"',"ttl_declaration_changes"),
                          ('frss:ttl="-60"','','ttl_declaration_changes'),
                          ('','frss:ttl="3600"','ttl_declaration_changes'),
                          ('frss:priority="hidden"','','priority_declaration_changes')]:
            r=compare(opml(feed(attrs=a)),opml(feed(attrs=b)))
            self.assertEqual(r["status"],"mismatch");self.assertEqual(r[field],1)

    def test_distinct_memberships_and_reorder(self):
        a=opml(folder("A",feed())+folder("B",feed()))
        b=opml(folder("B",feed())+folder("A",feed()))
        self.assertEqual(compare(a,b)["status"],"match")
        b=opml(folder("X",feed())+folder("B",feed()))
        r=compare(a,b);self.assertEqual((r["missing_memberships"],r["extra_memberships"]),(1,1))

    def test_label_and_pin(self):
        a=opml(feed());b=opml(feed(label="Changed"))
        self.assertEqual(compare(a,b)["label_changes"],1)
        with self.assertRaises(ValueError):review(a,b,"0"*64)

    def test_unsupported_and_duplicate(self):
        for a in [opml(feed()+feed()),opml(folder("A","")),
                  opml(feed(attrs='frss:ttl="0"')),
                  opml(feed(attrs='category="A"')),
                  opml(feed().replace('type="rss"','type="source"')),
                  opml(folder("A",feed())+folder("A",feed(url="https://example.invalid/b")))]:
            with self.assertRaises(ValueError):compare(a,a)
