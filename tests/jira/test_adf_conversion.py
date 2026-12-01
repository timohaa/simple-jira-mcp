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
