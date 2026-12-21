from __future__ import annotations

import pytest

from app.core.exceptions import (
    ApprovalRequiredError,
    SecurityViolationError,
    ToolExecutionError,
    ValidationError,
)
from app.tools.calculator import safe_calculate
from app.tools.file_tools import count_words, read_workspace_file


class TestCalculatorTool:
    def test_power_two_to_ten(self):
        assert safe_calculate("2**10") == "1024"

    def test_basic_arithmetic_and_unary(self):
        assert safe_calculate("(100 + 200) * -2 / 3") == "-200"

    def test_rejects_code_injection_import(self):
        with pytest.raises(SecurityViolationError):
            safe_calculate("__import__('os')")

    def test_rejects_function_calls(self):
        with pytest.raises(SecurityViolationError):
            safe_calculate("eval('1+1')")

    def test_rejects_division_by_zero(self):
        with pytest.raises(ValidationError):
            safe_calculate("10 / 0")

    def test_rejects_nested_exponent_dos(self):
        with pytest.raises(ValidationError):
            safe_calculate("((10**500)**500)")

    def test_word_count_rejects_oversized_text(self):
        with pytest.raises(ValidationError):
            count_words("a" * 1_000_001)


class TestFileAndWordTools:
    def test_read_notes_txt(self, temp_db):
        content = read_workspace_file("notes.txt")
        assert "1250" in content
        assert "cloud infrastructure" in content.lower()

    def test_blocks_path_traversal(self, temp_db):
        with pytest.raises(SecurityViolationError):
            read_workspace_file("../requirements.txt")

    def test_blocks_absolute_path(self, temp_db):
        with pytest.raises(SecurityViolationError):
            read_workspace_file("/etc/passwd")

    def test_missing_file_raises_tool_error(self, temp_db):
        with pytest.raises(ToolExecutionError):
            read_workspace_file("does_not_exist.txt")

    def test_word_count(self):
        assert count_words("one two   three\nfour") == "4"


class TestToolRegistry:
    def test_describe_tools_contains_all_registered(self, tool_registry):
        desc = tool_registry.describe_tools()
        for name in ("read_file", "word_count", "calculator", "remember", "recall", "write_file"):
            assert name in desc
        assert "[REQUIRES APPROVAL]" in desc

    async def test_missing_required_arguments_rejected(self, tool_registry):
        with pytest.raises(ValidationError):
            await tool_registry.execute("calculator", {})

    async def test_unexpected_arguments_rejected(self, tool_registry):
        with pytest.raises(ValidationError):
            await tool_registry.execute("word_count", {"text": "hi", "extra": 123})

    async def test_invalid_tool_name_rejected(self, tool_registry):
        with pytest.raises(ValidationError):
            await tool_registry.execute("nonexistent_tool", {})

    async def test_write_file_requires_approval(self, tool_registry, db_session):
        with pytest.raises(ApprovalRequiredError) as exc_info:
            await tool_registry.execute(
                "write_file",
                {"path": "blocked.txt", "content": "should not write"},
                db=db_session,
            )
        assert exc_info.value.details.get("approval_id")
