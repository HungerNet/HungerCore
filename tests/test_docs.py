'''Checks the links and the Python code blocks of the documentation.'''
import ast
import re
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PAGES = [ROOT / 'README.md', ROOT / 'examples' / 'README.md', *sorted((ROOT / 'docs').rglob('*.md'))]

FENCE = re.compile(r'^( *)```(\w*)\n(.*?)^\1```$', re.MULTILINE | re.DOTALL)
LINK = re.compile(r'\]\(([^)\s]+)\)')

pages = pytest.mark.parametrize('page', PAGES, ids=lambda page: str(page.relative_to(ROOT)))


def withoutCode(page):
    return FENCE.sub('', page.read_text(encoding='utf-8'))


def anchors(page):
    '''The anchors GitHub gives the headings of a page.'''
    headings = re.findall(r'^#+ (.+)$', withoutCode(page), re.MULTILINE)
    return {re.sub(r'[^\w\- ]', '', heading.lower()).replace(' ', '-') for heading in headings}


@pages
def test_links_lead_somewhere(page):
    for link in LINK.findall(withoutCode(page)):
        if link.startswith(('http://', 'https://')):
            continue
        path, _, anchor = link.partition('#')
        target = (page.parent / path).resolve() if path else page
        assert target.exists(), link
        if anchor:
            assert anchor in anchors(target), link


@pages
def test_python_blocks_are_valid(page):
    for _, language, code in FENCE.findall(page.read_text(encoding='utf-8')):
        if language == 'python':
            # snippets may use await outside of a function
            compile(textwrap.dedent(code), str(page), 'exec', ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
