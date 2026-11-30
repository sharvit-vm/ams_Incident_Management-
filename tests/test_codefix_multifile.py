import unittest
from pathlib import Path
from types import SimpleNamespace

from agents.code_fix import _allowed_fix_files, _validate_patch_scope
from tools.file_tool import set_edit_scope, reset_edit_scope, set_tool_context, reset_tool_context, write_fix


ROOT = str(Path(__file__).resolve().parents[1])


class MultiFileCodefixTests(unittest.TestCase):
    def test_scope_uses_explicit_proposals_not_affected_files(self):
        rca = SimpleNamespace(buggy_file="agents/code_fix.py", affected_files=["agents/rca.py"],
                              proposed_edit_files=["tools/file_tool.py"])
        self.assertEqual(_allowed_fix_files(rca), {"agents/code_fix.py", "tools/file_tool.py"})
        allowed = sorted(_allowed_fix_files(rca))
        self.assertTrue(_validate_patch_scope(rca, allowed, allowed, allowed)[0])
        self.assertFalse(_validate_patch_scope(rca, ["agents/code_fix.py", "agents/rca.py"],
                                               ["agents/code_fix.py", "agents/rca.py"], allowed)[0])

    def test_write_tool_rejects_outside_scope_before_mutating(self):
        repo_token, knowledge_token = set_tool_context(ROOT, "")
        scope_token = set_edit_scope(["agents/code_fix.py"])
        try:
            response = write_fix.invoke({"file_path": "agents/rca.py", "start_line": 1,
                                         "end_line": 1, "new_code": "SHOULD NOT BE WRITTEN"})
            self.assertIn("outside the approved scope", response)
        finally:
            reset_edit_scope(scope_token)
            reset_tool_context(repo_token, knowledge_token)


if __name__ == "__main__":
    unittest.main()
