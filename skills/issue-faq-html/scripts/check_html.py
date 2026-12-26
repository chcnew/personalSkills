"""Read-only checks for portable offline FAQ HTML. Standard library only."""
import argparse
from html.parser import HTMLParser
from pathlib import Path
import re
import sys


class FAQParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.errors = []
        self.ids = set()
        self.refs = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        ident = attrs.get('id')
        if ident:
            if ident in self.ids:
                self.errors.append('Duplicate ID: ' + ident)
            self.ids.add(ident)
        for key in ('href', 'xlink:href', 'src', 'srcset', 'poster', 'data', 'action'):
            if key not in attrs:
                continue
            value = (attrs[key] or '').strip()
            if key in ('href', 'xlink:href') and value.startswith('#') and len(value) > 1:
                self.refs.append(value[1:])
            else:
                self.errors.append('Non-anchor resource/link: ' + key + '=' + value)
        if tag in ('script', 'iframe', 'object', 'embed', 'base'):
            self.errors.append('Unsupported active/external element: ' + tag)
        if any(k.lower().startswith('on') for k in attrs):
            self.errors.append('Inline event handler found')
        if tag == 'meta' and attrs.get('http-equiv', '').lower() == 'refresh':
            self.errors.append('Meta refresh found')
        if tag == 'svg' and attrs.get('aria-hidden') != 'true':
            if attrs.get('role') != 'img' or not attrs.get('aria-labelledby'):
                self.errors.append('SVG needs role=img and aria-labelledby')
            self.refs.extend(attrs.get('aria-labelledby', '').split())

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)


def check(path):
    raw = Path(path).read_text(encoding='utf-8-sig')
    parser = FAQParser()
    parser.feed(raw)
    errors = parser.errors
    if re.search(r'\{\{[A-Z][A-Z0-9_]*\}\}', raw):
        errors.append('Unreplaced template slots')
    if re.search(r'(?i)\b[a-z]:[\\/]|file\s*:', raw):
        errors.append('Local drive path or file URI found')
    if re.search(r'/(?:Users|home)/[^\s<]+', raw):
        errors.append('Local home path found')
    if re.search(r'@import\b', raw, re.I):
        errors.append('CSS import found')
    for match in re.finditer(r'url\(\s*([\'"]?)(.*?)\1\s*\)', raw, re.I):
        value = match.group(2).strip()
        if value.startswith('#'):
            parser.refs.append(value[1:])
        else:
            errors.append('Non-local CSS/SVG resource: ' + value)
    errors.extend('Missing anchor/ID: ' + ref for ref in set(parser.refs) - parser.ids)
    return sorted(set(errors))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('html', type=Path)
    args = ap.parse_args()
    errors = check(args.html)
    for error in errors:
        print('FAIL:', error)
    if not errors:
        print('OK: offline resources, portable links, slots and IDs')
    return bool(errors)


if __name__ == '__main__':
    sys.exit(main())
