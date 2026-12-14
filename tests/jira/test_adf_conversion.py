"""Tests for ADF conversion utilities."""

import pytest

from simple_jira_mcp.jira.adf import adf_to_text, text_to_adf


def _doc(*paragraphs):
    return {
        "type": "doc",
        "version": 1,
        "content": [{"type": "paragraph", "content": list(p)} for p in paragraphs],
    }


def _text(value):
    return {"type": "text", "text": value}


BREAK = {"type": "hardBreak"}


class TestAdfToText:
    @pytest.mark.parametrize(
        "adf,text",
        [
            (_doc([_text("Hello world")]), "Hello world"),
            (_doc([_text("First")], [_text("Second")]), "First\n\nSecond"),
            # Bold mid-word splits the text into adjacent nodes; no spaces
            # may be inserted at the seams.
            (
                _doc(
                    [
                        _text("he"),
                        {"type": "text", "text": "ll", "marks": [{"type": "strong"}]},
                        _text("o"),
                    ]
                ),
                "hello",
            ),
            (_doc([_text("Line 1"), BREAK, _text("Line 2")]), "Line 1\nLine 2"),
            ({}, ""),
            (None, ""),
            ({"type": "doc", "version": 1, "content": []}, ""),
            (
                {
                    "type": "doc",
                    "version": 1,
                    "content": [
                        {
                            "type": "bulletList",
                            "content": [
                                {
                                    "type": "listItem",
                                    "content": [
                                        {
                                            "type": "paragraph",
                                            "content": [_text("Item 1")],
                                        }
                                    ],
                                },
                                {
                                    "type": "listItem",
                                    "content": [
                                        {
                                            "type": "paragraph",
                                            "content": [_text("Item 2")],
                                        }
                                    ],
                                },
                            ],
                        }
                    ],
                },
                "Item 1\n\nItem 2",
            ),
        ],
        ids=[
            "simple",
            "paragraphs",
            "marks-mid-word",
            "hard-break",
            "empty-dict",
            "none",
            "empty-content",
            "nested-list",
        ],
    )
    def test_extracts_text(self, adf, text):
        assert adf_to_text(adf) == text

    @pytest.mark.parametrize(
        "node,expected",
        [
            (
                {"type": "inlineCard", "attrs": {"url": "https://example.com"}},
                "https://example.com",
            ),
            (
                {"type": "mention", "attrs": {"id": "account-1", "text": "@User"}},
                "@User",
            ),
            ({"type": "status", "attrs": {"text": "Ready", "color": "green"}}, "Ready"),
            (
                {"type": "emoji", "attrs": {"text": "👍", "shortName": ":thumbsup:"}},
                "👍",
            ),
            ({"type": "emoji", "attrs": {"shortName": ":wave:"}}, ":wave:"),
            ({"type": "date", "attrs": {"timestamp": "86400000"}}, "1970-01-02"),
        ],
    )
    def test_inline_leaf(self, node, expected):
        """The recordings lack these inline nodes, so use ADF schema examples."""
        assert adf_to_text(_doc([node])) == expected

    @pytest.mark.parametrize("card_type", ["blockCard", "embedCard"])
    def test_block_card_is_its_own_block(self, card_type):
        """The recordings lack block cards, so use ADF schema examples."""
        adf = {
            "type": "doc",
            "version": 1,
            "content": [
                {"type": "paragraph", "content": [_text("Before")]},
                {"type": card_type, "attrs": {"url": "https://example.com/page"}},
                {"type": "paragraph", "content": [_text("After")]},
            ],
        }
        assert adf_to_text(adf) == "Before\n\nhttps://example.com/page\n\nAfter"

    @pytest.mark.parametrize("card_type", ["inlineCard", "blockCard", "embedCard"])
    @pytest.mark.parametrize(
        "card",
        [
            {},
            {"attrs": None},
            {"attrs": {}},
            {"attrs": {"url": 42}},
            {"attrs": {"data": {"@type": "Document", "name": "Page"}}},
        ],
        ids=["no-attrs", "null-attrs", "empty-attrs", "non-string-url", "data-only"],
    )
    def test_card_without_url_yields_no_text(self, card_type, card):
        """A card with no usable URL is dropped; its neighbours are kept."""
        node = {"type": card_type, **card}
        if card_type == "inlineCard":
            node = {"type": "paragraph", "content": [node]}
        adf = {
            "type": "doc",
            "version": 1,
            "content": [
                {"type": "paragraph", "content": [_text("Before")]},
                node,
                {"type": "paragraph", "content": [_text("After")]},
            ],
        }
        assert adf_to_text(adf) == "Before\n\nAfter"

    @pytest.mark.parametrize(
        "container_type,item_type",
        [
            ("taskList", "taskItem"),
            ("decisionList", "decisionItem"),
            ("mediaSingle", "caption"),
        ],
    )
    def test_inline_container_blocks_join_inline_nodes(self, container_type, item_type):
        """Task items, decision items, and media captions hold inline nodes directly."""
        adf = {
            "type": "doc",
            "version": 1,
            "content": [
                {
                    "type": container_type,
                    "content": [
                        {
                            "type": item_type,
                            "content": [
                                _text("Ask "),
                                {
                                    "type": "mention",
                                    "attrs": {"id": "account-1", "text": "@User"},
                                },
                                _text(" about "),
                                {
                                    "type": "text",
                                    "text": "prod",
                                    "marks": [{"type": "strong"}],
                                },
                                _text(" by "),
                                {"type": "date", "attrs": {"timestamp": "86400000"}},
                                BREAK,
                                {
                                    "type": "inlineCard",
                                    "attrs": {"url": "https://example.com/spec"},
                                },
                            ],
                        }
                    ],
                }
            ],
        }
        assert (
            adf_to_text(adf)
            == "Ask @User about prod by 1970-01-02\nhttps://example.com/spec"
        )


class TestTextToAdf:
    @pytest.mark.parametrize(
        "text,adf",
        [
            ("Hello world", _doc([_text("Hello world")])),
            ("", {"type": "doc", "version": 1, "content": []}),
            ("Para 1\n\nPara 2", _doc([_text("Para 1")], [_text("Para 2")])),
            ("Line 1\nLine 2", _doc([_text("Line 1"), BREAK, _text("Line 2")])),
            (
                "First line\nSecond line\n\nAnother paragraph",
                _doc(
                    [_text("First line"), BREAK, _text("Second line")],
                    [_text("Another paragraph")],
                ),
            ),
        ],
        ids=["simple", "empty", "paragraphs", "hard-break", "break-and-paragraph"],
    )
    def test_builds_document(self, text, adf):
        assert text_to_adf(text) == adf

    @pytest.mark.parametrize("separator", ["\r\n\r\n", "\n\n\n", "\r\r"])
    def test_normalizes_paragraph_breaks(self, separator):
        assert text_to_adf(f"First{separator}Second") == _doc(
            [_text("First")], [_text("Second")]
        )

    @pytest.mark.parametrize(
        "original",
        ["Hello world", "Para 1\n\nPara 2", "Line 1\nLine 2"],
        ids=["simple", "paragraphs", "hard-break"],
    )
    def test_roundtrip(self, original):
        assert adf_to_text(text_to_adf(original)) == original
